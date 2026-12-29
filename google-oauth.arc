; Google OAuth 2.0 ("Continue with Google") sign-in & onboarding.
;
; Credentials are read from environment variables:
;   GOOGLE_CLIENT_ID
;   GOOGLE_CLIENT_SECRET
;   GOOGLE_REDIRECT_URI (optional; defaults to <site-url*>/oauth-google-callback)
; or from arc/news/google-oauth.json:
;   {"client_id": "...", "client_secret": "...", "redirect_uri": "..."}
;
; Identity bindings persist in arc/news/google-accounts (Google `sub` -> username).

(= google-accounts-file* (+ newsdir* "google-accounts")
   google-oauth-config-file* (+ newsdir* "google-oauth.json")
   google-oauth-config-cache* nil
   google-oauth-config-mtime* nil
   sso-config-file* (+ newsdir* "sso-config.json")
   sso-config-cache* nil
   sso-config-mtime* nil
   google-oauth-lock* (make-lock 21 "google-oauth"))

(disktable google-sub->user* google-accounts-file*)

(or= google-oauth-states* (table)
     google-pending-signups* (table))

(def google-trim-slash (s)
  (let str (trim (string (or s "")))
    (if (and (> (len str) 1) (is (str (- (len str) 1)) #\/))
        (cut str 0 (- (len str) 1))
        str)))

(def google-default-redirect-uri ()
  (string (google-trim-slash (or (readenv "SITE_URL" nil) site-url* "http://localhost:8080"))
          "/oauth-google-callback"))

(def google-oauth-file-config ()
  (when (file-exists google-oauth-config-file*)
    (let mt (errsafe (modtime google-oauth-config-file*))
      (if (and google-oauth-config-cache* (is mt google-oauth-config-mtime*))
          google-oauth-config-cache*
          (awhen (errsafe (load-json google-oauth-config-file*))
            (= google-oauth-config-cache* it
               google-oauth-config-mtime* mt)
            it)))))

(def google-nonblank (x)
  (let s (trim (string (or x "")))
    (if (blank s) nil s)))

(def google-oauth-config ()
  (let fcfg (google-oauth-file-config)
    (withs (cid  (or (google-nonblank (readenv "GOOGLE_CLIENT_ID" nil))
                     (and (isa fcfg 'table) (google-nonblank fcfg!client_id))
                     "")
            csec (or (google-nonblank (readenv "GOOGLE_CLIENT_SECRET" nil))
                     (and (isa fcfg 'table) (google-nonblank fcfg!client_secret))
                     "")
            ruri (or (google-nonblank (readenv "GOOGLE_REDIRECT_URI" nil))
                     (and (isa fcfg 'table) (google-nonblank fcfg!redirect_uri))
                     (google-default-redirect-uri)))
      (obj client-id cid client-secret csec redirect-uri ruri))))

(def google-oauth-configured? ()
  (let cfg (google-oauth-config)
    (and (~blank cfg!client-id) (~blank cfg!client-secret))))

(def sso-file-config ()
  (when (file-exists sso-config-file*)
    (let mt (errsafe (modtime sso-config-file*))
      (if (and sso-config-cache* (is mt sso-config-mtime*))
          sso-config-cache*
          (awhen (errsafe (load-json sso-config-file*))
            (= sso-config-cache* it
               sso-config-mtime* mt)
            it)))))

(def sso-config ()
  (let fcfg (sso-file-config)
    (when (isa fcfg 'table)
      (withs (hub  (or (google-nonblank (readenv "SSO_HUB_URL" nil))
                       (google-nonblank fcfg!hub_url)
                       "")
              exch (or (google-nonblank (readenv "SSO_EXCHANGE_URL" nil))
                       (google-nonblank fcfg!exchange_url)
                       "")
              bind (or (google-nonblank (readenv "SSO_BIND_URL" nil))
                       (google-nonblank fcfg!bind_url)
                       "")
              host (or (google-nonblank (readenv "SSO_SITE_HOST" nil))
                       (google-nonblank fcfg!site_host)
                       "")
              sec  (or (google-nonblank (readenv "SSO_SECRET" nil))
                       (google-nonblank fcfg!secret)
                       ""))
        (obj hub-url (google-trim-slash hub)
             exchange-url exch
             bind-url bind
             site-host (downcase host)
             secret sec)))))

(def sso-configured? ()
  (let cfg (sso-config)
    (and cfg
         (~blank cfg!hub-url)
         (~blank cfg!exchange-url)
         (~blank cfg!site-host)
         (~blank cfg!secret))))

(def google-only-auth? ()
  (or (sso-configured?) (google-oauth-configured?)))

(def sso-norm-path (goto)
  (let g (safe-goto goto "/")
    (if (begins g "/") g (string "/" g))))

(def sso-hub-start-url (goto)
  (let cfg (sso-config)
    (string cfg!hub-url "/auth/start?site=" (urlencode cfg!site-host)
            "&goto=" (urlencode (sso-norm-path goto)))))

(def sso-hub-logout-url (goto)
  (withs (cfg  (sso-config)
          base (google-trim-slash (or (readenv "SITE_URL" nil) site-url* (string "https://" cfg!site-host)))
          ret  (string base (sso-norm-path goto)))
    (string cfg!hub-url "/auth/logout?return=" (urlencode ret))))

(def sso-exchange-ticket (code cfg)
  (let body (tostring (to-json (obj code code site cfg!site-host)))
    (let resp (errsafe
                (http-response cfg!exchange-url
                  (obj method "POST"
                       headers (list (list "Content-Type" "application/json")
                                     (list "X-SSO-Secret" cfg!secret))
                       body body
                       timeout 10
                       maxtime 15)))
      (when (and resp (is resp!status 200))
        (errsafe (from-json resp!body))))))

(def sso-bind-local! (sub uname cfg)
  (when (and cfg (~blank (or cfg!bind-url "")) (~blank (or sub "")) (~blank (or uname "")))
    (errsafe
      (http-response cfg!bind-url
        (obj method "POST"
             headers (list (list "Content-Type" "application/json")
                           (list "X-SSO-Secret" cfg!secret))
             body (tostring (to-json (obj google_sub sub site cfg!site-host local_username uname)))
             timeout 5
             maxtime 8)))))

(def sso-provision-local! (sub email preferred name cfg goto)
  (let uname (if (and (~blank (or preferred ""))
                      (goodname preferred 2 15)
                      (no (acct-exists preferred))
                      (no (username-conflicts preferred)))
                 preferred
                 (google-suggest-username email (or preferred name)))
    (create-acct uname (rand-string 64))
    (init-user uname)
    (when (profile uname)
      (= (uvar uname email) email)
      (save-prof uname))
    (note-acct-creation)
    (when (~blank (or sub ""))
      (w/lock google-oauth-lock*
        (= (google-sub->user* sub) uname)
        (todisk google-sub->user*)))
    (sso-bind-local! sub uname cfg)
    (prcookie (cook-user! uname))
    (= (logins* uname) (ip)
       (the me) uname)
    (hook 'register)
    (hook 'login)
    (safe-goto goto "/")))

(def google-oauth-show-button? ()
  (or (sso-configured?)
      (google-oauth-configured?)
      (let base (downcase (string (or (readenv "SITE_URL" nil) site-url* "")))
        (or (findsubseq "localhost" base)
            (findsubseq "127.0.0.1" base)))))

(def google-oauth-prune! ()
  (let now (seconds)
    (each k (keys google-oauth-states*)
      (let st (google-oauth-states* k)
        (when (or (no st) (> (- now (or st!created 0)) (* 10 min*)))
          (wipe (google-oauth-states* k)))))
    (each k (keys google-pending-signups*)
      (let p (google-pending-signups* k)
        (when (or (no p) (> (- now (or p!created 0)) (* 15 min*)))
          (wipe (google-pending-signups* k)))))))

(def google-state-cookie-header (state)
  (let secure (if (begins (downcase (google-default-redirect-uri)) "https://") "; Secure" "")
    (string "oauth_state=" state "; Path=/; Max-Age=600; SameSite=Lax; HttpOnly" secure)))

(def google-clear-state-cookie ()
  (let secure (if (begins (downcase (google-default-redirect-uri)) "https://") "; Secure" "")
    (prheader "Set-Cookie" (string "oauth_state=; Path=/; Max-Age=0; SameSite=Lax; HttpOnly" secure))))

(def google-auth-url (state cfg)
  (string "https://accounts.google.com/o/oauth2/v2/auth"
          "?client_id=" (urlencode cfg!client-id)
          "&redirect_uri=" (urlencode cfg!redirect-uri)
          "&response_type=code"
          "&scope=" (urlencode "openid email profile")
          "&state=" (urlencode state)
          "&prompt=select_account"))

(def google-exchange-code (code cfg)
  (let body (string "code=" (urlencode code)
                    "&client_id=" (urlencode cfg!client-id)
                    "&client_secret=" (urlencode cfg!client-secret)
                    "&redirect_uri=" (urlencode cfg!redirect-uri)
                    "&grant_type=authorization_code")
    (let resp (errsafe
                (http-response "https://oauth2.googleapis.com/token"
                  (obj method "POST"
                       headers (list (list "Content-Type" "application/x-www-form-urlencoded"))
                       body body
                       timeout 10
                       maxtime 15)))
      (when (and resp (is resp!status 200))
        (errsafe (from-json resp!body))))))

(def google-fetch-userinfo (access-token)
  (let resp (errsafe
              (http-response "https://openidconnect.googleapis.com/v1/userinfo"
                (obj method "GET"
                     headers (list (list "Authorization" (string "Bearer " access-token)))
                     timeout 10
                     maxtime 15)))
    (when (and resp (is resp!status 200))
      (errsafe (from-json resp!body)))))

(def google-clean-handle (raw)
  (let s (tostring
           (each c (downcase (string (or raw "")))
             (when (or (alphadig c) (in c #\- #\_))
               (writec c))))
    (let trimmed (if (> (len s) 15) (cut s 0 15) s)
      (if (goodname trimmed 2 15) trimmed "member"))))

(def google-suggest-username (email name)
  (let prefix (aif (pos #\@ (or email ""))
                   (cut email 0 it)
                   (or name "member"))
    (let base (google-clean-handle prefix)
      (if (and (goodname base 2 15) (no (acct-exists base)) (no (username-conflicts base)))
          base
          (let stem (cut base 0 (min 11 (len base)))
            (or (catch
                  (for i 1 99
                    (let cand (string stem i)
                      (when (and (goodname cand 2 15)
                                 (no (acct-exists cand))
                                 (no (username-conflicts cand)))
                        (throw cand)))))
                (string "u" (rand-string 6))))))))

(def google-user-disabled? (u)
  (and u (profile u) (uvar u ignore)))

(def google-find-user-by-email (email)
  (let target (downcase (trim (string (or email ""))))
    (when (~blank target)
      (catch
        (each u (users)
          (when (and (profile u)
                     (~google-user-disabled? u)
                     (is (downcase (trim (string (or (uvar u email) "")))) target))
            (throw u)))))))

(def google-sign-in-existing! (user goto)
  (when (and user (acct-exists user) (~google-user-disabled? user))
    (unless (profile user) (init-user user))
    (let cook (or (user-cookie user) (cook-user! user))
      (prcookie cook)
      (= (logins* user) (ip)
         (the me) user)
      (hook 'login)
      (safe-goto goto "/"))))

(def google-oauth-error-msg (code)
  (case (string (or code ""))
    "cancelled"  "Google sign-in was cancelled."
    "state"      "Your Google sign-in session expired. Please try again."
    "token"      "Could not complete Google sign-in. Please try again."
    "unverified" "Your Google account email must be verified to sign in."
    "disabled"   "This account has been disabled."
    "expired"    "Your sign-up link expired. Please click Continue with Google again."
    nil))

(defopr oauth-google
  (if (sso-configured?)
      (sso-hub-start-url (safe-goto arg!goto "/"))
      (no (google-oauth-configured?))
      "/oauth-google-setup"
      (withs (cfg   (google-oauth-config)
              state (rand-string 32)
              goto  (safe-goto arg!goto "/"))
        (w/lock google-oauth-lock*
          (google-oauth-prune!)
          (= (google-oauth-states* state)
             (obj created (seconds) ip (ip) goto goto)))
        (prheader "Set-Cookie" (google-state-cookie-header state))
        (google-auth-url state cfg))))

(defopr sso-callback
  (if (no (sso-configured?))
      "/login?gerr=token"
      (withs (cfg  (sso-config)
              code (trim (or arg!code ""))
              goto (safe-goto arg!goto "/"))
        (if (blank code)
            "/login?gerr=state"
            (let res (sso-exchange-ticket code cfg)
              (if (or (no res) (no (isa res 'table)) (no res!ok) (is res!ok 'false))
                  "/login?gerr=token"
                  (withs (sub      (trim (string (or res!google_sub "")))
                          email    (downcase (trim (string (or res!email ""))))
                          canon    (trim (string (or res!username "")))
                          localu   (trim (string (or res!local_username "")))
                          dname    (trim (string (or res!display_name "")))
                          bound    (and (~blank sub) (google-sub->user* sub)))
                    (if (and (~blank localu) (acct-exists localu))
                        (if (google-user-disabled? localu)
                            "/login?gerr=disabled"
                            (do (when (~blank sub)
                                  (w/lock google-oauth-lock*
                                    (= (google-sub->user* sub) localu)
                                    (todisk google-sub->user*)))
                                (or (google-sign-in-existing! localu goto)
                                    "/login?gerr=disabled")))
                        bound
                        (if (google-user-disabled? bound)
                            "/login?gerr=disabled"
                            (do (sso-bind-local! sub bound cfg)
                                (or (google-sign-in-existing! bound goto)
                                    "/login?gerr=disabled")))
                        (aif (google-find-user-by-email email)
                             (do (when (~blank sub)
                                   (w/lock google-oauth-lock*
                                     (= (google-sub->user* sub) it)
                                     (todisk google-sub->user*)))
                                 (sso-bind-local! sub it cfg)
                                 (or (google-sign-in-existing! it goto)
                                     "/login?gerr=disabled"))
                             (sso-provision-local! sub email canon dname cfg goto))))))))))

(defopr oauth-google-callback
  (google-clear-state-cookie)
  (if (no (google-oauth-configured?))
      "/oauth-google-setup"
      (~blank arg!error)
      "/login?gerr=cancelled"
      (withs (state     (trim (or arg!state ""))
              code      (trim (or arg!code ""))
              cook-st   (alref ((the req) 'cooks) "oauth_state")
              st-rec    nil)
        (w/lock google-oauth-lock*
          (google-oauth-prune!)
          (= st-rec (google-oauth-states* state))
          (when st-rec (wipe (google-oauth-states* state))))
        (if (or (blank state) (blank code) (no st-rec) (isnt state cook-st))
            "/login?gerr=state"
            (let cfg (google-oauth-config)
              (let tok (google-exchange-code code cfg)
                (if (or (no tok) (no (isa tok 'table)) (blank (or tok!access_token "")))
                    "/login?gerr=token"
                    (let info (google-fetch-userinfo tok!access_token)
                      (if (or (no info) (no (isa info 'table)) (blank (or info!sub "")))
                          "/login?gerr=token"
                          (let verified (and info!email_verified (isnt info!email_verified 'false))
                            (if (or (blank (or info!email "")) (no verified))
                                "/login?gerr=unverified"
                                (withs (sub   (string info!sub)
                                        email (downcase (trim (string info!email)))
                                        name  (trim (string (or info!name "")))
                                        goto  (safe-goto st-rec!goto "/")
                                        bound (google-sub->user* sub))
                                  (if bound
                                      (if (google-user-disabled? bound)
                                          "/login?gerr=disabled"
                                          (or (google-sign-in-existing! bound goto)
                                              "/login?gerr=disabled"))
                                      (aif (google-find-user-by-email email)
                                           (do (w/lock google-oauth-lock*
                                                 (= (google-sub->user* sub) it)
                                                 (todisk google-sub->user*))
                                               (or (google-sign-in-existing! it goto)
                                                   "/login?gerr=disabled"))
                                           (let ptok (rand-string 32)
                                             (w/lock google-oauth-lock*
                                               (= (google-pending-signups* ptok)
                                                  (obj created (seconds)
                                                       sub sub
                                                       email email
                                                       name name
                                                       goto goto
                                                       suggested (google-suggest-username email name))))
                                             (string "/oauth-google-complete?tok=" (urlencode ptok)))))))))))))))))

(def google-complete-signup (ptok raw-user)
  (let pending (w/lock google-oauth-lock*
                 (google-oauth-prune!)
                 (google-pending-signups* ptok))
    (if (no pending)
        "/login?gerr=expired"
        (let uname (trim (or raw-user ""))
          (if (no (goodname uname 2 15))
              (flink {google-complete-page ptok uname
                        "Usernames can only contain letters, digits, dashes, and underscores (2–15 characters)."})
              (or (acct-exists uname) (username-conflicts uname))
              (flink {google-complete-page ptok uname
                        "That username is already taken. Please choose another."})
              (do (create-acct uname (rand-string 64))
                  (init-user uname)
                  (when (profile uname)
                    (= (uvar uname email) pending!email)
                    (save-prof uname))
                  (note-acct-creation)
                  (w/lock google-oauth-lock*
                    (= (google-sub->user* pending!sub) uname)
                    (todisk google-sub->user*)
                    (wipe (google-pending-signups* ptok)))
                  (prcookie (cook-user! uname))
                  (= (logins* uname) (ip)
                     (the me) uname)
                  (hook 'register)
                  (hook 'login)
                  (safe-goto pending!goto "/")))))))

(def google-complete-page (ptok (o draft nil) (o msg nil))
  (let pending (google-pending-signups* ptok)
    (if (no pending)
        (login-page 'both (google-oauth-error-msg "expired") (list {} "/"))
        (minipage "Choose username"
          (tag (div class "auth-shell is-narrow")
            (tag (div class "auth-card")
              (tag (h1 class "auth-card-title") (pr "Finish creating your account"))
              (tag (p class "auth-card-sub")
                (pr "Signed in with Google as ")
                (tag (strong) (presc pending!email))
                (pr ". Pick your public username on " this-site* "."))
              (when msg
                (tag (div class "auth-alert") (presc msg)))
              (arform (google-complete-signup ptok arg!acct)
                (tag (div class "form-field")
                  (pr "<label class=\"form-label\" for=\"google-acct\">Username</label>")
                  (pr "<input id=\"google-acct\" class=\"form-input\" type=\"text\" name=\"acct\" value=\""
                      (tostring (presc (or draft pending!suggested "")))
                      "\" autocorrect=\"off\" spellcheck=\"false\" autocapitalize=\"off\" maxlength=\"15\" autofocus required>"))
                (tag (p class "form-hint")
                  (pr "2–15 characters (letters, digits, dashes, or underscores). Your email stays private."))
                (tag (div class "form-actions is-full")
                  (pr "<button class=\"btn-primary is-full\" type=\"submit\">Create account &amp; continue</button>")))))))))

(defop oauth-google-complete
  (google-complete-page (trim (or (arg "tok") (arg "t") ""))))

(defop oauth-google-setup
  (minipage "Google Sign-In Setup"
    (tag (div class "auth-shell is-narrow")
      (tag (div class "auth-card")
        (tag (h1 class "auth-card-title") (pr "Google Sign-In is almost ready"))
        (tag (p class "auth-card-sub")
          (pr "Add your Google OAuth 2.0 credentials to enable one-click Gmail sign-in on " this-site* "."))
        (tag (div class "submit-guide")
          (pr "Set ")
          (tag (code) (pr "GOOGLE_CLIENT_ID"))
          (pr " and ")
          (tag (code) (pr "GOOGLE_CLIENT_SECRET"))
          (pr " in your environment (or ")
          (tag (code) (pr "arc/news/google-oauth.json"))
          (pr "), and add this Authorized Redirect URI in Google Cloud Console:")
          (br2)
          (tag (code) (presc (google-default-redirect-uri))))
        (tag (div class "form-actions")
          (tag (a class "btn-secondary" href "login") (pr "← Back to sign in")))))))

(def google-signin-button (goto)
  (when (google-oauth-show-button?)
    (let dest (string "oauth-google?goto=" (urlencode (safe-goto goto "/")))
      (tag (div class "auth-oauth-wrap")
        (pr "<a class=\"btn-google\" href=\"" dest "\">"
            "<svg class=\"google-g-ico\" viewBox=\"0 0 24 24\" width=\"18\" height=\"18\" aria-hidden=\"true\">"
            "<path fill=\"#4285F4\" d=\"M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z\"/>"
            "<path fill=\"#34A853\" d=\"M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z\"/>"
            "<path fill=\"#FBBC05\" d=\"M5.27 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.98-3.09z\"/>"
            "<path fill=\"#EA4335\" d=\"M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z\"/>"
            "</svg>"
            "<span>Continue with Google</span>"
            "</a>")
        (unless (google-only-auth?)
          (tag (div class "auth-divider")
            (tag (span) (pr "or continue with username & password"))))))))
