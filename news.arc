#!./sharc

; News.  2 Sep 06.

; to run news: (nsv), then go to http://localhost:8080
; put usernames of admins, separated by whitespace, in arc/admins

; bug: somehow (+ votedir* nil) is getting evaluated.

(let port (readenv "PORT" 8080)
  (= this-site*    "Trader News"
     site-url*     (or (readenv "SITE_URL" nil)
                       "http://localhost:@port") ; no trailing slash
     hn-url*       "https://news.ycombinator.com"
     site-email*   "hi@@tradernews.fyi"
     parent-url*   "/"
     favicon-url*  ""
     site-desc*    "Finance-focused news and market community" ; for rss feed
     site-color*   (color 170 170 230)
     border-color* (color 198 176 146)))


; Structures

; Could add (html) types like choice, yesno to profile fields.  But not 
; as part of deftem, which is defstruct.  Need another mac on top of 
; deftem.  Should not need the type specs in user-fields.

(deftem profile
  id         nil
  name       nil
  created    (seconds)
  auth       0
  member     nil
  submitted  nil
  votes      nil   ; for now just recent, elts each (time id by sitename dir)
  karma      1
  avg        nil
  weight     .5
  ignore     nil
  email      nil
  about      nil
  showdead   t
  noprocrast nil
  firstview  nil
  lastview   nil
  maxvisit   (/ (* 20 min*) min*)
  minaway    (/ (* 3 hour*) min*)
  topcolor   nil
  keys       nil
  hidden     nil   ; ids of items this user has hidden from their listings
  favorites  nil   ; ids of items this user has marked as favorite
  collapsed  nil   ; ids of comments this user has collapsed
  visited    nil   ; normalized URLs this user has clicked/visited
  saved      nil   ; saved reading-list records ("url\ttitle\tsource\tid\tts")
  delay      0
  fetched    nil)  ; for imported profiles, the time we last re-fetched them

(deftem item
  id         nil
  type       nil
  by         nil
  ip         nil
  time       (seconds)
  url        nil
  title      nil
  text       nil
  votes      nil   ; elts each (time ip by dir score effects)
  score      0
  upvotes    0
  referral-bonus nil ; one-time bonus on a new post, independent of votes
  sockvotes  0
  flags      nil
  dead       nil
  deleted    nil
  parts      nil
  parent     nil
  kids       nil
  keys       nil
  fetched    nil)  ; for imported stories, the time we last re-fetched them


; Locking

(or= submit-lock*     (make-lock 10 "submit-lock*")
     rank-lock*       (make-lock 12 "rank-lock*")
     minid-lock*      (make-lock 20 "minid")
     ignore-log-lock* (make-lock 23 "ignore-log")
     vote-locks*      (table))

(= vote-stripes* 64)

(def vote-lock ((t u me))
  (let key (mod (string-hash (string u)) vote-stripes*)
    (or (vote-locks* key)
        (or= (vote-locks* key)
             (make-lock 11 "vote")))))


; Load and Save

(= newsdir*  (string arcdir* "news/")
   storydir* (string arcdir* "news/story/")
   profdir*  (string arcdir* "news/profile/")
   votedir*  (string arcdir* "news/vote/")
   frontdir* (string arcdir* "news/front/")
   chatdir*  (string arcdir* "news/chat/"))

(or= votes* (table) profs* (table))

(= initload-users* nil)

(def nsv ((o port (readenv "PORT" 8080)))
  (load-news)
  (serve port))

(def load-news ()
  (ensure-newsdirs)
  (load-userinfo)
  (ensure-market-backlog)
  (unless stories*
    (load-item-buckets)
    (load-items initload*)
    (ensure-topstories))
  (prime-market-backlog)
  (if (and initload-users* (empty profs*)) (load-users)))

(def ensure-newsdirs ()
  (map0 ensure-dir (list arcdir* newsdir* storydir*
                         votedir* profdir* frontdir* chatdir*)))

(def load-users ((o names (users)))
  (pr "load @(len names) users: ")
  (noisy-each 1000 u names
    (profile u)))


(def profile ((t u me))
  (or (profs* u)
      (whenlet p (load-prof u)
        (or= (profs* u) p))
      ; Re-create the news profile for a valid account if its profile file
      ; was lost, while keeping stale/orphaned cookies harmless.
      (when (and u (acct-exists u) (lookup-uid u))
        (init-user u)
        (profs* u))))

(def load-prof (u)
  ; Have to check goodname because some user ids come from http requests.
  ; So this is like safe-item.  Don't need a sep fn there though.
  (aand (goodname u)
        (lookup-uid u)
        (file-exists (prof-path it))
        (temload 'profile it)))

(def save-prof ((t u me))
  (let uid (user-id u)
    (ensure-dir (prof-dir uid))
    (save-table (profile u) (prof-path uid))
    u))

(def init-user (u)
  (ensure-uid u)
  (w/place-lock
    (unless (profs* u)
      (or= (votes* u) (table) 
           (profs* u) (inst 'profile 'id u))))
  (save-votes u)
  (save-prof u)
  u)


(def votes ((t u me))
  (or (votes* u)
      (whenlet v (load-votes u)
        (or= (votes* u) v))))

(def load-votes ((t u me))
  (aand (lookup-uid u)
        (file-exists (votes-path it))
        (load-table it)))

(def save-votes ((t u me))
  (let uid (user-id u)
    (ensure-dir (votes-dir uid))
    (save-table (votes* u) (votes-path uid))
    u))

(mac uvar (u k) `((profile ,u) ',k))
(mac my (k) `((profile) ,k))

; '(me) (quoted) rather than (t u me): macro defaults evaluate
; at expansion time, so (t u me) would bake in (the me)'s value
; at compile time -- nil -- in every call site. The quoted form
; keeps (me) in the expansion to be evaluated at each runtime call.

(mac karma   ((o u '(me))) `(uvar ,u karma))
(mac ignored ((o u '(me))) `(uvar ,u ignore))

(def verify-user (u)
  (whenlet uid (lookup-uid u)
    (and (acct-exists u)
         (file-exists:votes-path uid)
         (file-exists:prof-path uid)
         u)))

(def duplicate-user (old new)
  (assert (verify-user old)) ; user exists with old name.
  (assert (~verify-user new)) ; no user data with new name.

  ; load user
  (profile old)
  (votes old)

  ; duplicate user data.
  (= (profs* new) (profs* old)  ; profile
     (votes* new) (votes* old)) ; votes

  ; if the old user was an admin, make the new user an admin.
  (when (mem old admins*)
    (pushnew new admins*)
    (save-admins))

  ; duplicate uid.
  (link-uid new (user-id old))

  ; both usernames now point to same uid.
  (save-uids)

  ; duplicate account data; both usernames now have same pw.
  (copy-account old new)

  (save-pws)

  new)

; erases user data, but leaves the profile intact.

(def erase-user (u)
  (assert (verify-user u))
  (assert (isnt (uid->user* (user-id u)) u)
          "@u still owns uid @(user-id u); erasing would orphan it")

  ; load user
  (profile u)
  (votes u)

  (logout-user u)

  ; remove the username's data:
  (wipe (profs* u))       ; profile
  (wipe (votes* u))       ; votes
  (wipe (hpasswords* u))  ; password
  (wipe (dc-usernames*:downcase u)) ; downcased usernames
  (wipe (user->uid* u))   ; uid

  ; remove from admins list.
  (when (mem u admins*)
    (pull u admins*)
    (save-admins))

  ; now that the username's data is no longer in memory, save the
  ; uids and passwords.
  (save-uids)
  (save-pws)

  u)

; Written such that news still loads if killed at any point.

(def rename-user (old new)
  ; first, duplicate the user data.
  (duplicate-user old new)

  ; now that all data exists for both usernames, rename.
  (= (uvar new id) new
     (uid->user* (user-id new)) new)
  (save-prof new)
  (save-uids)

  ; wipe the comment cache, so that the rename shows up immediately.
  (each id (uvar new submitted)
    (uncache-comment id))

  ; lastly, remove all user data associated with old name.
  (erase-user old)

  new)

(def loaded-users ((o f idfn))
  (keys profs* f))

(def loaded-votes ((o f idfn))
  (keys votes* f))

(def user-key (k (t u me))
  ; Legacy stories can outlive their username-to-UID mapping.  In that case
  ; profile returns nil, and attempting to read its keys used to abort the
  ; whole page render.  Treat missing profile metadata as an ordinary absent
  ; user flag so one orphaned author cannot blank a listing.
  (and u (profile u) (mem k (uvar u keys))))

(defplace user-key (k (o u '(me)))
  `(mem ,k (uvar ,u keys)))

(def legacy-profile-user (uid)
  ; Older deployments can retain profile files after the reverse UID index was
  ; rewritten. Resolve and cache those trusted records so every profile-field
  ; read sees the same data, and one orphaned author cannot make a public
  ; listing render as an empty response.
  (and (exact uid)
       (aif (errsafe (temload 'profile (prof-path uid)))
            (do (= (profs* it!id) it)
                it!id))))

(def by (i)
  (or (uid->user* i!by)
      (legacy-profile-user i!by)
      ; Older curated backlog stories were written with the original
      ; marketbot UID. Resolve those records by their durable source tag so
      ; a UID change cannot blank the whole homepage.
      (and (is i!ip "market-backlog")
           market-backlog-author*)
      ; Keep the original local seed stories renderable when their temporary
      ; author UID is no longer present in arc/uids.
      (and (is i!by 1)
           market-backlog-author*)
      (err (uid-message i))))

(def uid-message (i)
  (+ "No such uid @{i!by}"
     (aif (the story) " on story @{it!id}")
     " from item @{i!id}"))

(def author (i (t u me)) (is u (by i)))

(def same-author (i s) (is (by i) (by s)))

(def same-ip (i s) (is i!ip s!ip))

; Need this because can create users on the server (for other apps)
; without setting up places to store their state as news users.

(def ensure-news-user ((t u me))
  (when (acct-exists u)
    (ensure-uid u)
    (unless (profile u)
      (init-user u))))

(defhook login ()
  (ensure-news-user)
  (newslog 'login))

(defhook register ()
  (set user-key!claimed)
  (save-prof)
  (newslog 'create))

(or= stories* nil comments* nil ; descending time
     items* (table) item-ids* (table) url->story* (table))

(diskvar minid* (+ newsdir* "min-id") 0)

(= initload* 15000)

(mac w/loading-items body
  `(w/the loading-items t
     (w/the loaded-items nil
       (after (do ,@body) ; required in case watchdog kills thread
         (only&insert-items (the loaded-items))))))

(def loading-items () (the loading-items))

; Could be smarter about preloading by keeping track of popular pages.

; Reading is the whole cost here -- a stat, an open and a parse per item --
; and none of it touches shared state, so it splits across threads cleanly
; (2.8x on 8).  Registration stays on this thread: register-item pushes to
; (the loaded-items), which is thread-local, so a worker doing it would
; strand everything it loaded.

(= load-item-threads* 8)

(def load-items ((o n) (o threads load-item-threads*))
  (system:list "rm" "-f" (string storydir* "*/*.tmp"))
  (let ids (rem items* (firstn n (all-item-ids)))
    (prn "load @(len ids) items:")
    (w/loading-items
      (each i (parallel read-item ids (batch-size (len ids) threads))
        (awhen i
          (or= (items* it!id) it)
          (register-item it))))))

(def load-item-buckets ((o buckets (item-buckets)))
  (prn "load @(len buckets) item buckets:")
  (noisy-each 1 bucket buckets
    (or= (item-ids* bucket) (item-ids bucket))))

(def merge-item-lists (xs ys . zs)
  (if zs
      (apply merge-item-lists (merge-item-lists xs ys) zs)
      ; (compare < !id) is slightly misleading: it's used to sort items
      ; with equal ids. The resulting list is in desending order.
      (dedup-items (merge (compare < !id) (copylist xs) (copylist ys)))))

(def dedup-items (xs)
  (dedup xs !id))

(def item-buckets ()
  (aand (dirs storydir*)
        ; `almost` cuts each trailing "/" leaving a numeric string.
        (sort > (map int:almost it))))

(def item-ids (bucket)
  (aand (dir (string storydir* bucket))
        (sort > (map int it))))

(def cached-item-ids (bucket)
  (item-ids* bucket))

(def all-item-ids ()
  (mappend cached-item-ids (item-buckets)))

(mac each-item-id (var . body)
  `(each ,var (all-item-ids)
     ,@body))

(mac each-item (var . body)
  (w/uniq id
    `(w/loading-items
       (each-item-id ,id
         (whenlet ,var (item ,id)
           ,@body)))))

(def ensure-topstories ()
  (aif (errsafe (readfile1 (+ newsdir* "topstories")))
       (let items (keep idfn (w/loading-items (map item it)))
         (w/lock rank-lock*
           (= ranked-stories* items)))
       (do (prn "ranking stories.") 
           (flushout)
           (gen-topstories))))

(def astory   (i) (is i!type 'story))
(def acomment (i) (is i!type 'comment))
(def apoll    (i) (is i!type 'poll))

(def item (id)
  (or (items* id)
      (whenlet i (read-item id)
        (lets cur (or= (items* id) i)
          (when (ex cur i)
            (register-item i))))))

(def sameitem (compare is !id))
(def compitem (compare >  !time))

(mac put-item (i var (o cmp 'compitem) (o same 'sameitem))
  `(w/lock rank-lock* (= ,var (reinsert-sorted ,cmp ,i ,var ,same))))

(mac add-item (i var (o cmp 'compitem))
  `(w/lock rank-lock* (= ,var (insert-sorted ,cmp ,i ,var))))

(mac pull-item (i var (o same 'sameitem))
  `(w/lock rank-lock* (= ,var (rem ,i ,var ,same))))

(def read-item (id)
  (aand (safe-id id) (temload 'item (item-path it))))

(def register-item (i)
  (if (loading-items) (push i (the loaded-items))
      (metastory i)   (add-item i stories*)
      (acomment i)    (add-item i comments*))
  (unless (blank i!url)
    (awhen (astory&live i)
      (register-url i i!url))))

(def save-item (i)
  (let exists (id-exists i!id)
    (ensure-dir (item-dir i!id))
    (save-table i (item-path i!id))
    (unless exists
      (insortnew > i!id (item-ids* (item-bucket i!id))))))

(def new-item-id ()
  (w/lock minid-lock*
    (do1 (evtil (-- minid*) ~id-exists)
         (todisk minid*))))

(def rewind-item-id (id)
  (w/lock minid-lock*
    (when (is minid* id)
      (do1 (evtil (++ minid*) (orf [>= _ 0] id-exists))
           (todisk minid*)))))

; these must stay constant after deploying news.

(= item-bucket-size* 5000
   prof-bucket-size* 5000
   vote-bucket-size* 5000)

(def bucket-id (id (o size 5000))
  (if (< id 0)
      (aand (bucket-id (- id) size)
            (- it 1)) ; skip -0
      (trunc:/ id size)))

(def item-bucket  (id) (bucket-id  id item-bucket-size*))
(def prof-bucket (uid) (bucket-id uid prof-bucket-size*))
(def vote-bucket (uid) (bucket-id uid vote-bucket-size*))

(def item-dir  (id)  (string storydir* (item-bucket id) "/"))
(def prof-dir  (uid) (string profdir* (prof-bucket uid) "/"))
(def votes-dir (uid) (string votedir* (vote-bucket uid) "/"))

(def item-path (id) (and id (string (item-dir id) id)))
(def prof-path (uid) (and uid (string (prof-dir uid) uid)))
(def votes-path (uid) (and uid (string (votes-dir uid) uid)))

; Note that duplicates are only prevented of items that have at some 
; point been loaded. 

(def register-url (i url)
  (= (url->story* (canonical-url url)) i!id))

; redefined later

(or= stemmable-sites* (table))

(def canonical-url (url)
  (if (stemmable-sites* (sitename url))
      (cut url 0 (pos #\? url))
      url))

(def kids (i) (map item i!kids))

; For use on external item references (from urls).  Checks id is int 
; because people try e.g. item?id=363/blank.php

(def safe-item (id)
  (aif (safe-id id) (item it)))

(def safe-id     (id) (ok-id:saferead id))
(def safe-uid    (id) (ok-uid:saferead id))
(def safe-int    (id) (ok-int:saferead id))
(def safe-whole  (id) (ok-whole:saferead id))
(def safe-posint (id) (ok-posint:saferead id))

(def id-exists (id) (file-exists (item-path id)))

(def ok-id     (id) (and (exact id) (id-exists id) id))
(def ok-uid    (id) (and (exact id) (uid->user* id) id))
(def ok-int    (id) (and (exact id) id))
(def ok-whole  (id) (and (exact id) (>= id 0) id))
(def ok-posint (id) (and (exact id) (> id 0) id))

(def dead (i)          i!dead)
(def deleted (i)       i!deleted)
(def announcement (i)  (mem 'announce i!keys))
(def imported (i)      (mem 'imported i!keys))
(def dupe (i)          (mem 'dupe i!keys))
(def redact ((t u me)) (user-key 'redact u))

(defplace dead         (i) `(,i 'dead))
(defplace deleted      (i) `(,i 'deleted))
(defplace announcement (i) `(mem 'announce (,i 'keys)))
(defplace imported     (i) `(mem 'imported (,i 'keys)))
(defplace dupe         (i) `(mem 'dupe (,i 'keys)))
(defplace redact       (u) `(mem 'redact (uvar ,u keys)))

(def live (i) (no (dead|deleted i)))

(def redacted (i) (redact:by i))

(def kill (i how)
  (unless (dead i)
    (log-kill i how)
    (uncache-comment i!id)
    (set (dead i))
    (save-item i)))

(or= kill-log* nil)

(def log-kill (i (t how me))
  (push (list i!id how) kill-log*))

(def loaded-item-ids ()
  (sort > (keys items*)))

(mac each-loaded-item (var . body)
  (w/uniq g
    `(each ,g (loaded-item-ids)
       (whenlet ,var (items* ,g)
         ,@body))))

(def loaded-items (test)
  (each-loaded-item i (test&out i)))

(def newslog args (apply srvlog 'news (ip) (or (me) "()") args))


; Ranking

; Votes divided by the age in hours to the gravityth power.
; Would be interesting to scale gravity in a slider.

(= gravity* 1.8 timebase* (* 2 hour*) front-threshold* 1
   nourl-factor* .4 lightweight-factor* .3)

(def frontpage-rank (s (o scorefn realscore) (o gravity gravity*))
  (if (announcement s) inf
      (imported s)     0
                       (news-score s scorefn gravity)))

(def news-score (s (o scorefn realscore) (o gravity gravity*))
  (* (news-score-base (- (scorefn s) 0.5) (item-age s) gravity)
     (frontpage-penalty s)))


(def news-score-base (score age (o gravity gravity*))
  (/ (news-score-mul score)
     (news-score-div age gravity)))

(def news-score-mul (score)
  (if (> score 0) (expt score .8) score))

(def news-score-div (age (o gravity gravity*))
  (let secs (+ (* age min*) timebase*)
    (expt (/ secs hour*) gravity)))

(def frontpage-penalty (s)
  (if (~in s!type 'story 'poll) .5
      (blank s!url)             nourl-factor*
      (lightweight s)           (min lightweight-factor* 
                                     (contro-factor s))
                                (contro-factor s)))

(def contro-factor (s)
  (aif (check (visible-family s nil) [> _ 20])
       (contro-score (realscore s) it)
       1))

(def contro-score (score ncomments)
  (min 1 (expt (/ score ncomments) 2)))

(def realscore (i)
  (+ (- i!score i!sockvotes)
     (if (is i!type 'story) (* (or i!upvotes 0) upvote-rank-bonus*) 0)))

(disktable lightweights* (+ newsdir* "lightweights"))

(def lightweight (s)
  (or (dead s)
      (mem 'rally s!keys)  ; title is a rallying cry
      (mem 'image s!keys)  ; post is mainly image(s)
      (lightweights* (sitename s!url))
      (lightweight-url s!url)))

(defmemo lightweight-url (url)
  (in (downcase (last (tokens url #\.))) "png" "jpg" "jpeg"))

(def item-age (i) (minutes-since i!time))

(def user-age ((t u me)) (minutes-since (uvar u created)))

; Only looks at the 10000 most recent stories, which might one day be a 
; problem if there is massive spam. 

(def gen-topstories ()
  (w/lock rank-lock*
    (= ranked-stories* (rank-stories nil 10000 (memo frontpage-rank)))))

(def save-topstories ()
  (let file (+ newsdir* "topstories")
    (w/lock (save-lock file)
      (writefile (map !id ranked-stories*) file))))
 
(def rank-items (n consider scorefn (o test idfn))
  (bestn n (compare > scorefn) (latest-items test nil consider)))

(def rank-stories (n consider scorefn (o test idfn))
  (rank-items n consider scorefn metastory&test))

(def rank-comments (n consider scorefn (o test idfn))
  (rank-items n consider scorefn acomment&test))

(def latest-items (test (o stop) (o n) (o noisy))
  (w/noisy iter noisy
    (each-item i
      (if (or (and stop (stop i))
              (and n (<= n 0)))
          (break))
      (when (test i)
        (out i)
        (if n (-- n))
        (iter)))))

(def insert-items (xs)
  (let items (items-by-type xs)
    (w/lock rank-lock*
      (= stories*  (merge-item-lists stories* items!story items!poll)
         comments* (merge-item-lists comments* items!comment)))
    (hook 'initload items))
  xs)

; gives a table whose each key is an item type, like !story or
; !comment, and whose value is a list of items of that type in
; descending order.

(def items-by-type (xs)
  (lets items (table)
    (each i xs
      (push i (items i!type)))
    ; ensure items are in descending id order
    (zaptable [sort (compare > !id) _] items)))

(def latest-items-by-type ((o n) (o noisy))
  (items-by-type:latest-items idfn nil n noisy))

; redefined later

(def metastory (i) (and i (in i!type 'story 'poll)))

(or= topstories-dirty* nil)

(def adjust-rank (s (o scorefn frontpage-rank))
  (put-item s ranked-stories* (compare > (memo scorefn)))
  (set topstories-dirty*))

(defbg topstories (* 30 sec*)
  (when topstories-dirty*
    ; clear this first, so a change during the save re-dirties
    (wipe topstories-dirty*)
    (w/lock rank-lock*
      (= ranked-stories* (firstn 10000 ranked-stories*)))
    (save-topstories)))

; If something rose high then stopped getting votes, its score would
; decline but it would stay near the top.  Newly inserted stories would
; thus get stuck in front of it. I avoid this by regularly adjusting 
; the rank of a random top story.

;(defbg rerank-random (* 30 sec*) (rerank-random))

(def rerank-random ()
  (when ranked-stories*
    (adjust-rank (ranked-stories* (rand (min 50 (len ranked-stories*)))))))

(def topstories (n (o threshold front-threshold*))
  (retrieve n (andf shown [>= (realscore _) threshold]) ranked-stories*))

(= max-delay* 10)

(def cansee (i (t user me))
  (if (deleted i) (admin user)
      (dead i)    (or (author i user) (seesdead user))
      (flagged i) (or (author i user) (seesdead user))
      (delayed i) (author i user)
      t))

(let mature (table)
  (def delayed (i)
    (and (no (mature i!id))
         (acomment i)
         (or (< (item-age i) (min max-delay* (uvar (by i) delay)))
             (do (set (mature i!id))
                 nil)))))

(def seesdead ((t user me))
  (or (and user (profile user) (uvar user showdead))
      (editor user)))

(def visible (items)
  (keep shown items))

(def shown (i) (cansee&~hidden i))

(def cansee-descendant (c (t user me))
  (or (cansee c user)
      (some [cansee-descendant (item _) user]
            c!kids)))
  
(def editor ((t u me))
  (and u (or (admin u) (> (uvar u auth) 0))))

(def member ((t u me))
  (and u (or (admin u) (uvar u member))))


; Page Layout

(= logo-url* "trader-chart.svg")
(= favicon-url* "trader-chart.svg")

(unless (empty favicon-url*)
  (defopr favicon.ico favicon-url*))

; redefined later

(def gen-css-url ()
  (gentag link rel 'stylesheet type 'text/css href (static-src "news.css")))

(attribute html lang opstring)

(def seo-esc-attr (s)
  (multisubst '(("&" "&amp;") ("\"" "&quot;") ("<" "&lt;") (">" "&gt;"))
              (string (or s ""))))

(def seo-canonical-url ()
  (let p (or (op) "")
    (if (in p "" "news" "index.html")
        (string site-url* "/")
        (is p "item")
        (aif (arg "id")
             (string site-url* "/item?id=" (urlencode it))
             (string site-url* "/item"))
        (is p "from")
        (aif (arg "site")
             (string site-url* "/from?site=" (urlencode it))
             (string site-url* "/from"))
        (string site-url* "/" p))))

(def seo-item-obj ()
  (when (is (or (op) "") "item")
    (aand (arg "id") (errsafe (safe-item it)))))

(def seo-head-tags (title)
  (let it (seo-item-obj)
    (let default-desc "Live global market indexes, constituent stock news, and curated daily macro, company, technical, and podcast links for serious investors and traders."
      (let desc (if (and it it!title)
                    (string it!title
                            (if (and it!url (~blank it!url))
                                (string " (" (sitename it!url) ")")
                                "")
                            " — Read and discuss on Trader News.")
                    default-desc)
        (let canon (seo-canonical-url)
          (let tstr (or title this-site*)
            (pr "<meta name=\"description\" content=\"" (seo-esc-attr desc) "\">")
            (pr "<link rel=\"canonical\" href=\"" (seo-esc-attr canon) "\">")
            (pr "<link rel=\"alternate\" type=\"application/rss+xml\" title=\"Trader News RSS\" href=\"/rss\">")
            (pr "<meta property=\"og:site_name\" content=\"Trader News\">")
            (pr "<meta property=\"og:type\" content=\"" (if it "article" "website") "\">")
            (pr "<meta property=\"og:title\" content=\"" (seo-esc-attr tstr) "\">")
            (pr "<meta property=\"og:description\" content=\"" (seo-esc-attr desc) "\">")
            (pr "<meta property=\"og:url\" content=\"" (seo-esc-attr canon) "\">")
            (pr "<meta property=\"og:image\" content=\"" (seo-esc-attr (string site-url* "/og/default.png?v=2")) "\">")
            (pr "<meta property=\"og:image:type\" content=\"image/png\">")
            (pr "<meta property=\"og:image:width\" content=\"1200\">")
            (pr "<meta property=\"og:image:height\" content=\"630\">")
            (pr "<meta property=\"og:image:alt\" content=\"" (seo-esc-attr tstr) "\">")
            (pr "<meta name=\"twitter:card\" content=\"summary_large_image\">")
            (pr "<meta name=\"twitter:title\" content=\"" (seo-esc-attr tstr) "\">")
            (pr "<meta name=\"twitter:description\" content=\"" (seo-esc-attr desc) "\">")
            (pr "<meta name=\"twitter:image\" content=\"" (seo-esc-attr (string site-url* "/og/default.png?v=2")) "\">")
            (pr "<meta name=\"twitter:image:alt\" content=\"" (seo-esc-attr tstr) "\">")
            (when (in (or (op) "") "" "news" "index.html")
              (pr "<script type=\"application/ld+json\">{\"@" "context\":\"https://schema.org\",\"@" "type\":\"WebSite\",\"name\":\"Trader News\",\"url\":\"" (seo-esc-attr site-url*) "/\",\"description\":\"" (seo-esc-attr default-desc) "\"}</script>"))
            (when (and it it!title)
              (pr "<script type=\"application/ld+json\">{\"@" "context\":\"https://schema.org\",\"@" "type\":\"DiscussionForumPosting\",\"headline\":\"" (seo-esc-attr it!title) "\",\"url\":\"" (seo-esc-attr canon) "\",\"author\":{\"@" "type\":\"Person\",\"name\":\"" (seo-esc-attr (or it!by "Trader News")) "\"},\"interactionStatistic\":{\"@" "type\":\"InteractionCounter\",\"interactionType\":\"https://schema.org/CommentAction\",\"userInteractionCount\":" (len (or it!kids nil)) "}}</script>"))))))))

(mac npage (title . body)
  `(do (referral-track-page)
     (tag (html lang "en" op (op)) ; op lets hn.js know which listing it's on
     (tag head
       (pr "<meta charset=\"utf-8\">")
       (gentag meta name "referrer" content "origin")
       (gentag meta name "viewport" content "width=device-width, initial-scale=1.0")
       (let _seo-title ,title
         (seo-head-tags _seo-title)
         (tag title (presc _seo-title)))
       (gentag meta name "google-adsense-account" content "ca-pub-2870053035926518")
       (pr "<script async src=\"https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2870053035926518\" crossorigin=\"anonymous\"></script>")
       (pr "<script>try{if(localStorage.getItem('trader-news.theme.v1')==='dark')document.documentElement.setAttribute('data-theme','dark');var _r=localStorage.getItem('trader-news.market-regime.v1');if(_r==='green'||_r==='red'||_r==='flat')document.documentElement.setAttribute('data-market-regime',_r);}catch(_){}</script>")
       (gen-css-url)
       (gentag link rel "shortcut icon" href favicon-url*)
       (tag (script src (static-src "market-data.js")))
       (tag (script src (static-src "company-profiles.js")))
       (tag (script src (static-src "company-sectors.js")))
       (tag (script src (static-src "market-companies.js")))
       (tag (script src (static-src "company-colors.js")))
       (tag (script src (static-src "hn.js")))
       (tag (script src (static-src "reader-kit.js")))
       (tag (script src (static-src "native-filters.js")))
       (tag (script src (static-src "market-explorer.js")))
       (tag (script src (static-src "pulse.js")))
       (tag (script src (static-src "referral.js")))
       (when (and (bound 'ads-enabled) (ads-enabled))
         (tag (script src (static-src "smalldocs-ad.js")))))
     (tag body 
       (center
         (tag (table id 'hnmain border 0 cellpadding 0 cellspacing 0 width "85%"
                     bgcolor sand)
           ,@body))))))

(or= pagefns* nil)

(mac fulltop (lid label title whence . body)
  (w/uniq (gi gl gt gw)
    `(with (,gi ,lid ,gl ,label ,gt ,title ,gw ,whence)
       (npage (+ (if ,gt (+ ,gt bar*) "") this-site*)
         (if (check-procrast)
             (do (pagetop 'full ,gi ,gl ,gt ,gw)
                 (hook 'page ,gl)
                 ,@body)
             (row (procrast-msg ,gw)))))))

(mac longpage (t1 lid label title whence . body)
  (w/uniq gt
    (set (ignored-scopeids* gt)) ; ignore gt because (msec) is unique
    `(let ,gt ,t1
       (fulltop ,lid ,label ,title ,whence
         (tag (tr id "bigbox")
           (td ,@body))
         (trtd (vspace 10)
               (color-stripe (main-color))
               (br)
               ;(center
               ;(br)
               (center
                 (or (hook 'longfoot) (footer))
                 (admin-bar (- (msec) ,gt) ,whence)))))))

(def footer ()
  (when (me) (referral-banner))
  (tag (div class "site-footer")
    (pr "<div class=\"footer-hub-dir\" aria-label=\"Explore Trader News hubs\">"
        "<div class=\"footer-hub-row\"><span class=\"footer-hub-k\">Digests &amp; Screens</span>"
          "<a href=\"/2026\" data-hub-link=\"footer:2026\">2026 in Review</a>"
          "<a href=\"/today\" data-hub-link=\"footer:today\">Today</a>"
          "<a href=\"/archive\" data-hub-link=\"footer:archive\">Archive</a>"
          "<a href=\"/sources\" data-hub-link=\"footer:sources\">Sources</a>"
          "<a href=\"/topics\" data-hub-link=\"footer:topics\">Topics</a>"
          "<a href=\"/podcasts\" data-hub-link=\"footer:podcasts\">Podcasts</a>"
          "<a href=\"/this-week\" data-hub-link=\"footer:this-week\">This Week</a>"
          "<a href=\"/mega-caps\" data-hub-link=\"footer:mega-caps\">Mega-Caps</a>"
          "<a href=\"/dividends\" data-hub-link=\"footer:dividends\">High Dividends</a>"
          "<a href=\"/value\" data-hub-link=\"footer:value\">Low P/E Value</a>"
          "<a href=\"/movers\" data-hub-link=\"footer:movers\">Top Movers</a>"
          "<a href=\"/rss\" data-rss-modal=\"1\" data-hub-link=\"footer:rss\">RSS Feed</a>"
          "<a href=\"/llms.txt\" data-hub-link=\"footer:llms\">llms.txt</a>"
        "</div>"
        "<div class=\"footer-hub-row\"><span class=\"footer-hub-k\">Global Indexes</span>"
          "<a href=\"/index/sp500\" data-hub-link=\"footer:idx-sp500\">S&amp;P 500</a>"
          "<a href=\"/index/nasdaq-100\" data-hub-link=\"footer:idx-ndx\">Nasdaq-100</a>"
          "<a href=\"/index/dow30\" data-hub-link=\"footer:idx-dow\">Dow 30</a>"
          "<a href=\"/index/ftse-100\" data-hub-link=\"footer:idx-ftse\">FTSE 100</a>"
          "<a href=\"/index/dax\" data-hub-link=\"footer:idx-dax\">DAX 40</a>"
          "<a href=\"/index/nikkei-225\" data-hub-link=\"footer:idx-nikkei\">Nikkei 225</a>"
          "<a href=\"/indexes\" data-hub-link=\"footer:indexes\">All 14 Indexes</a>"
        "</div>"
        "<div class=\"footer-hub-row\"><span class=\"footer-hub-k\">Regions &amp; Sectors</span>"
          "<a href=\"/region/us\" data-hub-link=\"footer:reg-us\">US Markets</a>"
          "<a href=\"/region/europe\" data-hub-link=\"footer:reg-eu\">Europe Markets</a>"
          "<a href=\"/region/asia\" data-hub-link=\"footer:reg-asia\">Asia-Pacific</a>"
          "<a href=\"/sectors\" data-hub-link=\"footer:sectors\">All 11 Sectors</a>"
          "<a href=\"/sector/tech\" data-hub-link=\"footer:sec-tech\">Technology Stocks</a>"
          "<a href=\"/sector/financials\" data-hub-link=\"footer:sec-fin\">Financials</a>"
          "<a href=\"/sector/healthcare\" data-hub-link=\"footer:sec-health\">Healthcare</a>"
        "</div>"
        "</div>")
    (spanclass yclinks
      (w/bars
        (link "Home"      "/")
        (link "Today"     "/today")
        (link "This Week" "/this-week")
        (link "Indexes"   "/indexes")
        (link "Sectors"   "/sectors")
        (link "Movers"    "/movers")
        (link "Mega-Caps" "/mega-caps")
        (link "Dividends" "/dividends")
        (link "Value"     "/value")
        (link "Regions"   "/regions")
        (link "RSS"       "/rss")
        (link "Chat"      "chat")
        (link "Submit"    "submit")
        (link "Lists"     "lists")
        (link "Analytics" "analytics")
        (link "Advertise" "advertise")
        (link "Terms"     "https://allthenews.fyi/terms")
        (link "Privacy"   "https://allthenews.fyi/privacy")
        (link "Copyright" "https://allthenews.fyi/terms#copyright")
        (link "Contact"   "mailto:hi@@allthenews.fyi")))
    (tag (div class "site-footer-credit")
      (pr "Operated by Odd Solutions Ltd · ")
      (tag (a href "mailto:hi@@allthenews.fyi") (pr "hi@@allthenews.fyi"))
      (pr " · ")
      (tag (a href hn-url* target "_blank" rel "noopener")
        (pr "Inspired by Hacker News"))
      (pr " · ")
      (tag (a href "https://github.com/shawwn/sharc"
              target "_blank" rel "noopener")
        (pr "Fork of Sharc")))))

(def gc ((o full t))
  (sb-ext::gc :full full))

(def memory-after-gc ()
  (gc)
  (memory))

(def megabytes (xs)
  (string (num:/ (sum object-size xs) 1000.0 1000.0) "MB"))

(def item-count ()
  (sum len:cached-item-ids (keys item-ids*)))

(def admin-bar (elapsed whence)
  (when (or (admin) arg!perf)
    (br2)
    (w/bars
      (pr (num:len fns*) " fnids")
      (pr "loaded " (num:len items*) " of " (num:item-count) " items"
          " (@(megabytes (vals items*)))")
      (pr (num:len:loaded-users) " of " (num maxuid*) " users"
          " (@(megabytes (vals profs*)))")
      (pr (num:len:loaded-votes) " of " (num maxuid*) " votes"
          " (@(megabytes (vals votes*)))")
      (let m (memory-after-gc)
        (pr (num m) " total bytes (" (num (/ m (max 1 (len items*)))) " B/item)"))
      (pr (num elapsed 3 t t) " msec")
      (when (admin)
        (link "settings" "newsadmin")
        (link "backlog" "backlog")
        (hook 'admin-bar whence)))))

(def color-stripe (c)
  (tag (table width "100%" cellspacing 0 cellpadding 1)
    (tr (tdcolor c))))

(mac shortpage (lid label title whence . body)
  `(fulltop ,lid ,label ,title ,whence
     (trtd ,@body)))

(mac minipage (label . body)
  `(npage (+ ,label bar* this-site*)
     (pagetop 'full 'bare ,label ,label (string (op)))
     (trtd ,@body)))

(def msgpage (msg (o title))
  (minipage (or title "Message")
    (tag (div class "auth-shell is-narrow")
      (tag (div class "auth-card")
        (tag (h1 class "auth-card-title") (presc (or title "Notice")))
        (tag (p class "auth-card-body") (pr msg))
        (tag (div class "auth-card-actions")
          (tag (a class "btn-secondary" href "/") (pr "← Back to home")))))))


; Page top

(= sand (color 246 246 239) textgray (gray 130))

; The market strip spans the logo, navigation, and account cells below it.
(attribute td colspan opnum)

(def main-color ((t user me))
  (aif (and user (uvar user topcolor))
       (hex>color it)
       site-color*))

(def site-or-hn-url ()
  ; Trader News navigation should stay on Trader News.  hn-url* remains the
  ; upstream integration host for the scraper and account-claim flow.
  "/")

(def pagetop (switch lid label (o title) (o whence))
; (tr (tdcolor black (vspace 5)))
  (tr (tdcolor (main-color)
          (tag (table class "market-shell" border 0 cellpadding 0 cellspacing 0 width "100%"
                    style "padding:2px")
          (tag (colgroup)
            (tag (col class "hn-logo-col"))
            (tag (col class "hn-brand-col"))
            (tag (col class "hn-account-col")))
          (when (and (isnt lid 'bare) (isnt label "advertise"))
            (tag (tr)
              (tag (td class "market-cell" colspan "3" style "padding:0 0 3px 0;")
                (market-strip)
                (when (bound 'ad-sidebar-card) (ad-sidebar-card)))))
          (tag (tr class "hn-header-row") (gen-logo)
              (when (is switch 'full)
                (tag (td class "hn-brand-cell" style "line-height:12pt; height:10px;")
                  (spanclass pagetop
                    (tag (b class 'hnname)
                      (link this-site* (site-or-hn-url)))
                    (toprow label))))
             (if (is switch 'full)
                 (tag (td class "hn-account-cell" style "text-align:right;padding-right:4px;")
                   (spanclass pagetop (topright whence)))
                 (tag (td style "line-height:12pt; height:10px;")
                   (spanclass pagetop (prbold label))))))))
  (each f pagefns* (f))
  (spacerow 10))

; Finance overview. This stays deliberately close to HN's compact header while
; giving the finance edition one glanceable layer above the navigation.
(attribute input placeholder opstring)
(attribute div role opstring)
(attribute span aria-live opstring)
(attribute button data-range opstring)
(attribute button data-region opstring)
(attribute button data-sort opstring)
(attribute button data-view opstring)

(def market-strip ()
  (tag (div id "market-strip" class "market-strip tn-sleek")
    (tag (div class "market-strip-head tn-slim-head")
      (tag (div class "tn-head-left")
        (pr "<div class=\"pane-size-group\" role=\"group\" aria-label=\"Panel width\"><button id=\"market-slim\" class=\"pane-size-btn\" type=\"button\" title=\"Narrow sidebar (wider article feed)\" aria-label=\"Narrow sidebar\" aria-pressed=\"false\"><svg class=\"tn-slim-ico-narrow\" width=\"14\" height=\"14\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/><path d=\"M15 3v18\"/><path d=\"m8 9 3 3-3 3\"/></svg><svg class=\"tn-slim-ico-wide noshow\" width=\"14\" height=\"14\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/><path d=\"M15 3v18\"/><path d=\"m10 15-3-3 3-3\"/></svg></button><button id=\"market-expand\" class=\"pane-size-btn\" type=\"button\" title=\"Full screen\" aria-label=\"Full screen\" aria-pressed=\"false\"><svg class=\"tn-fs-ico-open\" width=\"14\" height=\"14\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><polyline points=\"15 3 21 3 21 9\"/><polyline points=\"9 21 3 21 3 15\"/><line x1=\"21\" x2=\"14\" y1=\"3\" y2=\"10\"/><line x1=\"3\" x2=\"10\" y1=\"21\" y2=\"14\"/></svg><svg class=\"tn-fs-ico-close noshow\" width=\"14\" height=\"14\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><polyline points=\"4 14 10 14 10 20\"/><polyline points=\"20 10 14 10 14 4\"/><line x1=\"14\" x2=\"21\" y1=\"10\" y2=\"3\"/><line x1=\"3\" x2=\"10\" y1=\"21\" y2=\"14\"/></svg></button></div>")
        (tag (span id "market-live-dot" class "market-live-dot"))
        (tag (span id "market-regime-pill" class "market-regime-pill") (pr "Live"))
        (tag (span id "market-live-age" class "market-live-age") (pr "")))
      (tag (div class "market-head-actions")
        (pr "<button id=\"market-toggle\" class=\"tn-mobile-toggle\" type=\"button\" title=\"Hide markets\" aria-expanded=\"true\"><span class=\"tn-toggle-label\">Hide</span><svg class=\"tn-toggle-ico-up\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m18 15-6-6-6 6\"/></svg><svg class=\"tn-toggle-ico-down noshow\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m6 9 6 6 6-6\"/></svg></button>")))
    (tag (div id "market-mobile-preview" class "market-mobile-preview")
      (tag (div id "market-breadth" class "market-breadth noshow")
        (tag (div class "market-breadth-track")
          (tag (div id "market-breadth-up" class "market-breadth-up"))
          (tag (div id "market-breadth-down" class "market-breadth-down")))
        (tag (span id "market-breadth-label" class "market-breadth-label") (pr "")))
      (tag (div class "market-preview-wrap")
        (tag (div id "market-preview-rail" class "market-preview-rail")))
      (tag (div class "market-preview-foot")
        (tag (span class "market-preview-hint")
          (pr "Swipe live indexes · tap any card for charts & company news"))
        (tag (button id "market-preview-expand" class "market-preview-expand" type "button")
          (pr "Explore markets ▾"))))
    (tag (div id "market-body" class "market-body is-level-indexes is-mode-grid")
      (tag (div id "market-explorer-bar" class "mkt-explorer-bar")
        (tag (div class "mkt-nav-row")
          (tag (div class "mkt-nav-left")
            (pr "<div id=\"market-mode-switch\" class=\"mkt-mode-switch\" role=\"tablist\" aria-label=\"Market explorer view\"><button class=\"mkt-mode-btn is-selected\" type=\"button\" data-mode=\"indexes\" aria-selected=\"true\">Indexes</button><button class=\"mkt-mode-btn\" type=\"button\" data-mode=\"sectors\" aria-selected=\"false\">Sectors</button></div>")
            (tag (div id "market-crumbs" class "mkt-crumbs") (pr "Global Indexes")))
          (tag (div id "market-grid-ranges" class "mkt-grid-ranges")
            (tag (button class "market-range mkt-grange-btn is-selected" type "button" data-range "1d") (pr "1D"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "5d") (pr "5D"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "1mo") (pr "1M"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "3mo") (pr "3M"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "6mo") (pr "6M"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "ytd") (pr "YTD"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "1y") (pr "1Y"))
            (tag (button class "market-range mkt-grange-btn" type "button" data-range "5y") (pr "5Y"))))
        (tag (div id "market-level0-controls" class "mkt-controls-row")
          (tag (div class "mkt-pill-group")
            (tag (button class "market-filter mkt-region-btn is-selected" type "button" data-region "all") (pr "All (14)"))
            (tag (button id "market-tab-live" class "market-filter mkt-region-btn mkt-live-tab noshow" type "button" data-region "live") (pr "Live"))
            (tag (button class "market-filter mkt-region-btn" type "button" data-region "US") (pr "US"))
            (tag (button class "market-filter mkt-region-btn" type "button" data-region "Europe") (pr "Europe"))
            (tag (button class "market-filter mkt-region-btn" type "button" data-region "Asia") (pr "Asia"))
            (tag (button id "market-tab-pinned" class "market-filter mkt-region-btn mkt-pin-tab noshow" type "button" data-region "pinned") (pr "★ Pinned")))
          (tag (input id "market-global-search" class "mkt-search-input" type "text" placeholder "Jump to any stock or index…" autocomplete "off")))
        (tag (div id "market-sector-controls" class "mkt-controls-row mkt-sector-controls noshow")
          (pr "<div class=\"mkt-pill-group\"><button class=\"market-filter mkt-sreg-btn is-selected\" type=\"button\" data-sregion=\"all\">All</button><button class=\"market-filter mkt-sreg-btn\" type=\"button\" data-sregion=\"US\">US</button><button class=\"market-filter mkt-sreg-btn\" type=\"button\" data-sregion=\"Europe\">Europe</button><button class=\"market-filter mkt-sreg-btn\" type=\"button\" data-sregion=\"Asia\">Asia</button></div>")
          (pr "<select id=\"market-sector-index\" class=\"mkt-select\" aria-label=\"Filter sectors by index\"><option value=\"all\">All Indexes</option></select>")
          (pr "<div class=\"mkt-pill-group mkt-ssort-group\"><button class=\"market-filter mkt-ssort-btn is-selected\" type=\"button\" data-ssort=\"marketCap\">Largest</button><button class=\"market-filter mkt-ssort-btn\" type=\"button\" data-ssort=\"move\">Movers</button><button class=\"market-filter mkt-ssort-btn\" type=\"button\" data-ssort=\"gainers\">Gainers</button><button class=\"market-filter mkt-ssort-btn\" type=\"button\" data-ssort=\"losers\">Losers</button><button class=\"market-filter mkt-ssort-btn\" type=\"button\" data-ssort=\"name\">A–Z</button></div>")
          (tag (input id "market-sector-search" class "mkt-search-input" type "text" placeholder "Search companies, tickers, or what they do…" autocomplete "off")))
        (tag (div id "market-level1-controls" class "mkt-controls-row noshow")
          (tag (div class "mkt-pill-group")
            (tag (button class "market-filter mkt-csort-btn is-selected" type "button" data-sort "move") (pr "Movers"))
            (tag (button class "market-filter mkt-csort-btn" type "button" data-sort "gainers") (pr "Gainers"))
            (tag (button class "market-filter mkt-csort-btn" type "button" data-sort "losers") (pr "Losers"))
            (tag (button class "market-filter mkt-csort-btn" type "button" data-sort "marketCap") (pr "Market Cap")))
          (pr "<select id=\"market-index-sector\" class=\"mkt-select\" aria-label=\"Filter index by sector\"><option value=\"all\">All Sectors</option></select>")
          (tag (input id "market-constituent-search" class "mkt-search-input" type "text" placeholder "Search in index…" autocomplete "off"))
          (tag (div class "mkt-view-toggle")
            (tag (button id "market-index-chart-btn" class "mkt-idx-chart-btn" type "button" title "Open full interactive index chart") (pr "Index Chart ↗"))
            (tag (button class "mkt-view-btn is-selected" type "button" data-view "grid") (pr "Grid"))
            (tag (button class "mkt-view-btn" type "button" data-view "list") (pr "List")))))
      (tag (div id "market-tile-stage" class "mkt-tile-stage")
        (tag (div id "market-tile-grid" class "mkt-tile-grid"))
        (tag (div id "market-grid-foot" class "mkt-grid-foot noshow")
          (tag (button id "market-grid-more" class "mkt-more-btn" type "button") (pr "Show more charts ▾"))))
      (tag (div id "market-sector-stage" class "tn-sector-stage noshow"))
      (tag (div id "market-detail" class "market-detail noshow")
      (tag (div class "market-detail-head")
        (tag (div class "market-detail-left-head")
          (tag (button id "market-detail-back" class "mkt-detail-back" type "button" title "Back to previous grid") (pr "← Back"))
          (tag (div class "market-detail-title")
            (tag (span id "market-detail-name") (pr "S&P 500"))
            (tag (span id "market-detail-symbol" class "market-symbol") (pr "^GSPC"))))
        (tag (div class "market-detail-value")
          (tag (span id "market-detail-last") (pr "--"))
          (tag (span id "market-detail-change" class "market-change") (pr "--"))
          (tag (span id "market-detail-extended" class "market-detail-extended") (pr ""))))
      (tag (div class "market-detail-grid")
        (tag (div class "market-chart-card")
          (tag (div class "market-range-bar")
            (tag (span class "market-card-label") (pr "interactive chart"))
            (tag (div id "market-ranges" class "market-ranges")
              (market-range-button "1d" "1D")
              (market-range-button "5d" "5D")
              (market-range-button "1mo" "1M")
              (market-range-button "3mo" "3M")
              (market-range-button "6mo" "6M")
              (market-range-button "ytd" "YTD")
              (market-range-button "1y" "1Y")
              (market-range-button "5y" "5Y")))
          (tag (div id "market-chart" class "market-chart"))
          (tag (div id "market-chart-caption" class "market-chart-caption")
            (pr "Server-cached market data, may be delayed.")))
        (tag (div id "market-company-detail" class "market-company-detail noshow")
          (tag (div class "market-company-detail-head")
            (tag (div id "market-company-detail-name" class "market-detail-title") (pr "Company detail"))
            (tag (div class "market-company-detail-controls")
              (tag (button id "market-company-pin" class "market-company-pin" type "button" title "Pin stock to your browser") (pr "☆ Pin"))
              (tag (button id "market-company-detail-close" class "market-company-detail-close" type "button") (pr "index chart"))))
          (tag (div id "market-company-detail-meta" class "market-company-detail-meta") (pr ""))
          (tag (div id "market-company-detail-description" class "market-company-detail-description") (pr ""))
          (tag (div id "market-company-detail-links" class "market-company-detail-links") (pr ""))
          (tag (div id "market-company-detail-metrics" class "market-company-detail-metrics")))
        (tag (div id "market-detail-hops" class "mkt-detail-hops noshow"))
        (tag (div class "market-constituents-card")
          (tag (div class "market-constituents-head")
            (tag (div class "market-card-label") (pr "Constituents"))
            (tag (span id "market-constituent-count" class "market-count") (pr "--"))
            (tag (span class "market-membership-note") (pr "click any company for chart & news")))
          (tag (div class "market-constituent-scroll")
            (tag (div class "market-constituent-legend")
              (market-column-sort-button "market-sort-name" "company")
              (market-column-sort-button "market-sort-price" "price")
              (market-column-sort-button "market-sort-day" "day")
              (tag (button id "market-sort-move" class "market-column-sort market-legend-move market-legend-range" type "button" title "Sort by selected range") (pr "1D"))
              (market-column-sort-button "market-sort-market-cap" "market cap")
              (market-column-sort-button "market-sort-pe" "P/E")
              (market-column-sort-button "market-sort-yield" "yield")
              (tag (span class "market-legend-freshness") (pr "price age")))
            (tag (div id "market-constituents" class "market-constituents")))
          (tag (div class "market-constituent-foot")
            (tag (span id "market-constituent-summary" aria-live "polite") (pr "")))))))
    (tag (div class "market-strip-foot")
      (tag (span id "market-source" aria-live "polite") (pr "Server cache warming. Prices may be delayed."))
      (tag (span id "market-regime" class "market-strip-hint") (pr "click any chart tile to drill in")))))

(def market-index-button (id name symbol)
  (tag (button id id class "market-index" type "button" title "Expand market details")
    (tag (span class "market-index-head")
      (tag (span class "market-index-name") (pr name))
      (tag (span class "market-index-badge") (pr "")))
    (tag (span class "market-index-reading")
      (tag (span class "market-index-last") (pr "--"))
      (tag (span class "market-index-change") (pr "--"))
      (tag (span class "market-index-extended") (pr "")))))

(def market-index-compact-button (id name symbol)
  (tag (button id id class "market-index is-compact" type "button" title "View index chart & details")
    (tag (span class "market-index-status") (pr ""))
    (tag (span class "market-index-name") (pr name))
    (tag (span class "market-index-change") (pr "--"))))

(def market-column-sort-button (id label)
  (tag (button id id class "market-column-sort" type "button"
               title (+ "Sort by " label))
    (pr label)))

(def market-range-button (range label)
  (tag (button class "market-range" type "button" title (+ "Show " label " performance")
               id (+ "market-range-" range))
    (pr label)))

(def gen-logo ()
  (tag (td style "width:18px;padding-right:4px")
    (tag (a href parent-url*)
      (tag (img class "trader-logo" src logo-url* width 18 height 18
                style "display:block;")))))

(or= toplabels* '(nil "home" "new" "threads" "past" "comments" "lists" "chat" "terms" "advertise" "submit" "login" "sign in" "create account" "choose username" "google sign-in setup" "reset password" "message" "confirm" "add comment" "*"))

; redefined later

(def toprow (label)
  (let l (and label (downcase label))
    (w/bars
      (toplink "home" "/" (if (in (op) '|| 'news) "home" l))
      (if (me) (toplink "threads" (threads-url) l))
      (toplink "chat" "chat" l)
      (hook 'toprow label)
      (toplink "submit" "submit" l)
      (unless (or (no l) (mem l toplabels*) (begins l "reset password"))
        (fontcolor white (presc label))))))

(def toplink (name dest label)
  (tag-if (is name label) (span class 'topsel)
    (link name dest)))

(def topright (whence (o showkarma t))
  (when (me)
    (userlink (me) nil t (if (me) 'me))
    (when showkarma
      (pr " (")
      (tag (span id 'karma)
        (pr (karma)))
      (pr ")"))
    (pr " | "))
  (if (me)
      (link "logout" (logout-url whence) "logout")
      (link "login"  (login-url  whence) "login")))

(def logout-url (whence)
  (string "logout?goto=" (urlencode:safe-goto whence)
          "&auth=" (auth-for (me) "logout")))

(def login-url (whence)
  (string "login?goto=" (urlencode:safe-goto whence)))

(= noob-time* (* 14 day*)) ; how long a user's name is colored green

(def noob ((t u me) (t i story))
  (and u (if i
             (bynoob i u)
             (< (since (uvar u created)) noob-time*))))

(def bynoob (i (o u (by i)))
  (and u (< (- (user-age u) (item-age i))
            (/ noob-time* min*))))

; News-Specific Defop Variants

(mac defopt (name test msg . body)
  `(defop ,name
     (if (,test (me))
         (do ,@body)
         (login-page 'both (+ "Please log in" ,msg ".")
                     (list {} (string ',name (reassemble-args)))))))

(mac defopg (name . body) `(defopt ,name idfn   ""                     ,@body))
(mac defope (name . body) `(defopt ,name editor " as an editor"        ,@body))
(mac defopa (name . body) `(defopt ,name admin  " as an administrator" ,@body))

(def pagems ()
  (or (the ms) (msec)))

(mac opexpand (definer name parms . body)
  `(,definer ,name
     (with (user (me) ip (ip))
       (= (the ms) (msec))
       (with ,(mappend [list _ `(arg ',_)] parms)
         (newslog ',name ,@parms)
         ,@body))))

(or= newsop-names* nil)

(mac newsopr body
  `(opexpand defopr ,@body))

(mac newsop body
  `(do (pushnew ',(car body) newsop-names*)
       (opexpand defop ,@body)))

(mac newsopg body
  `(do (pushnew ',(car body) newsop-names*)
       (opexpand defopg ,@body)))

(mac adop (name parms . body)
  (w/uniq g
    `(opexpand defopa ,name ,parms
       (let ,g (string ',name)
         (shortpage nil ,g ,g ,g
           ,@body)))))

(mac edop (name parms . body)
  (w/uniq g
    `(opexpand defope ,name ,parms
       (let ,g (string ',name)
         (shortpage nil ,g ,g ,g
           ,@body)))))

(load "backlog.arc")
(load "market-feed.arc")
(load "chat.arc")
(load "referrals.arc")
(load "ads.arc")
(load "google-oauth.arc")

(defop analytics
  (shortpage nil nil "Analytics" "analytics"
    (tag (div class "analytics-page")
      (pr "<div id=\"live-analytics-root\" class=\"live-analytics-root\" data-site=\"Trader News\"><div class=\"la-loading\">Loading live analytics…</div></div>")
      (tag (script src (static-src "analytics-dashboard.js"))))))


; News Admin

(defopa newsadmin
  (newslog 'newsadmin)
  (newsadmin-page))

; Note that caching* is reset to val in source when restart server.

(def nad-fields ()
  `((num      caching         ,caching*                       t t)
    (posint   perpage         ,perpage*                       t t)
    (posint   threads-perpage ,threads-perpage*               t t)
    (yesno    autoreload      ,autoreload*                    t t)
    (bigtoks  comment-kill    ,comment-kill*                  t t)
    (bigtoks  comment-ignore  ,comment-ignore*                t t)
    (bigtoks  lightweights    ,(sort < (keys lightweights*))  t t)))

; Need a util like vars-form for a collection of variables.
; Or could generalize vars-form to think of places (in the setf sense).

(def newsadmin-page ()
  (shortpage nil nil "newsadmin" "newsadmin"
    (tag u (ulink "manage spam sites" (spamsites-page)))
    (br2)
    (vars-form (nad-fields)
               (fn (name val)
                 (case name
                   caching            (= caching* val)
                   perpage            (= perpage* val)
                   threads-perpage    (= threads-perpage* val)
                   autoreload         (= autoreload* val)
                   comment-kill       (todisk comment-kill* val)
                   comment-ignore     (todisk comment-ignore* val)
                   lightweights       (todisk lightweights* (memtable val))))
               {do "newsadmin"})
    (br2)
    (urform (let subject arg!id
              (if (profile subject)
                  (do (killallby subject)
                      (submitted-url subject))
                  "newsadmin"))
      (single-input "" 'id 20 "kill all by"))
    (br2)
    (urform (do (set-ip-ban arg!ip t)
                "newsadmin")
      (single-input "" 'ip 20 "ban ip"))))

(def spamsites-page ()
  (minipage "Spam Sites"
    (para "When a user submits a site from these domains, they'll be"
          " shown the message \"Stop spamming us\" and the item"
          " won't be submitted.")
    (para "(Only for annoyingly high-volume spammers. For ordinary"
          " spammers it's enough to ban their sites and ip"
          " addresses.)")
    (para)
    (br)
    (sptab
      (each site (sort < (keys big-spamsites*))
        (row (pr site) (tag u (ulink "remove"
                                (newslog 'remove-spamsite site)
                                (wipe (big-spamsites* site))
                                (todisk big-spamsites*)
                                (spamsites-page))))))
    (br)
    (uform (iflet site (sitename arg!url)
                  (do (newslog 'add-spamsite site)
                      (set (big-spamsites* site))
                      (todisk big-spamsites*)
                      (spamsites-page))
                  (pr "Bad url."))
      (single-input "" 'url 20 "add spam url"))
    (br)
    (link "Back" "newsadmin")))


; Users

(newsop user (id uid)
  (aif (only&profile id)
        (user-page id)
       (safe-uid uid)
        (user-page (uid->user* it))
        (pr "No such user.")))

(def prjson (x)
  (to-json x (is (downcase arg!print) "pretty")))

(newsopr user.json (id)
  (responding type-header*!json (prn)
    (prjson:user-api id)))

(def user-api (user)
  (w/me nil
    (whenlet p (profile user)
      (obj about     (check p!about ~blank)
           created   p!created
           id        p!id
           karma     p!karma
           submitted (keep cansee:item p!submitted)))))

(def user-page (user)
  (shortpage nil nil (+ "Profile: " user) (user-url user)
    (profile-form user)
    (hook 'user user)))

(def profile-form (user)
  (let prof (profile user)
    (when (and (me user) (blank prof!email))
      (alert-msg "Please put a valid address in the email field, or we
                 won't be able to send you a new password if you
                 forget yours.  Your address is only visible to you
                 and us.  Crawlers and other users can't see it."))
    (vars-form (user-fields user)
               (fn (name val)
                 (when (and (is name 'ignore) val (no prof!ignore))
                   (log-ignore user 'profile))
                 (when (and (is name 'topcolor)
                            (is val (hexrep site-color*)))
                   (wipe val))
                 (if (is name 'redact)
                     (= (redact user) val)
                     (= (prof name) val)))
               {do (save-prof user)
                   (user-url user)})))

(def alert-msg (msg)
  (zerotable
    (tr (tdcolor (color 255 255 170)
          (tag (table cellpadding 5 width "100%")
            (row msg))))))

(= topcolor-threshold* 0)

(= email-msg*
  (tostring
    (tag (font size 2)
      (pr "Only admins see your email below. To share publicly,"
          " add to the 'about' box."))))

(def user-fields ((t user me))
  (withs (e (editor)
          a (admin)
          w (me user)
          k (and w (> (karma user) topcolor-threshold*))
          u (or a w)
          m (or a (and (member user) (member)))
          p (profile user))
    `((raw     user        ,(user-field user)                        t   nil)
      (string  name        ,(p 'name)                               ,m  ,(and m u))
      (string  created     ,(text-age:user-age user)                 t   nil)
      (int     auth        ,(p 'auth)                               ,e  ,a)
      (yesno   member      ,(p 'member)                             ,a  ,a)
      (posint  karma       ,(p 'karma)                               t  ,a)
      (num     avg         ,(p 'avg)                                ,a  nil)
      (yesno   ignore      ,(p 'ignore)                             ,e  ,e)
      (num     weight      ,(p 'weight)                             ,a  ,a)
      (mdtext2 about       ,(p 'about)                               t  ,u)
      (raw     nil         ,(tostring:spacerow 5)                   ,u  nil)
      (string  nil         ,email-msg*                              ,u  nil)
      (string  email       ,(p 'email)                              ,u  ,u)
      (yesno   redact      ,(redact user)                           ,u  ,u)
      (yesno   showdead    ,(p 'showdead)                           ,u  ,u)
      (yesno   noprocrast  ,(p 'noprocrast)                         ,u  ,u)
      (string  firstview   ,(p 'firstview)                          ,a   nil)
      (string  lastview    ,(p 'lastview)                           ,a   nil)
      (posint  maxvisit    ,(p 'maxvisit)                           ,u  ,u)
      (posint  minaway     ,(p 'minaway)                            ,u  ,u)
      (sexpr   keys        ,(p 'keys)                               ,a  ,a)
      (hexcol  topcolor    ,(hexrep:main-color user)                ,k  ,k)
      ,@(topcolor-default p u)
      (int     delay       ,(p 'delay)                              ,u  ,u)
      (string  nil         ,(resetpw-link)                          ,w   nil)
      (string  nil         ,(user-submissions-link user)             t   nil)
      (string  nil         ,(user-comments-link user)                t   nil)
      (string  nil         ,(user-hidden-link user)                 ,u   nil)
      (string  nil         ,(upvoted-links user)                    ,u   nil)
      (string  nil         ,(favorited-links u user)                 t   nil)
      (raw     nil         ,(tostring:spacerow 10)                   t   nil)
      (string  nil         ,(claim-link user)                        t   nil)
      )))

(def topcolor-default (p u)
  (when (p 'topcolor)
    `((string  default     ,(hexrep site-color*)                    ,u  nil))))

(def user-field (user)
  (tostring
    (tag (tr class 'athing)
      (tag (td valign 'top)
        (pr "user:"))
      (tag (td timestamp (uvar user created))
        (userlink user nil (me))))))

(def resetpw-link ()
  (tostring:underlink "reset password" "resetpw"))

(def claim-link ((o user))
  (when (can-claim)
    (let url (string "claim" (if user "?id=") user)
      (tostring:underlink "claim account" url))))

(def user-submissions-link ((t user me))
  (tostring:underlink "submissions" (submitted-url user)))

(def user-comments-link ((t user me))
  (tostring:underlink "comments" (threads-url user)))

(def user-hidden-link ((t user me))
  (when (hidden-items user)
    (tostring:underlink "hidden" (hidden-url user))))

(def upvoted-links ((t user me))
  (when (uvar user votes)
    (tostring
      (underlink "upvoted submissions" (upvoted-url user))
      (pr " / ")
      (underlink "comments" (upvoted-url user t)))))

(def favorited-links ((o u) (t user me))
  (if u
      (tostring
        (underlink "favorite submissions" (favorites-url user))
        (pr " / ")
        (underlink "comments" (favorites-url user t))
        (sp)
        (tag i
          (pr " (publicly visible)")))
      (tostring
        (underlink "favorites" (favorites-url user)))))


; Main Operators

; remember to set caching to 0 when testing non-logged-in 

; these are configurable via /newsadmin

(or= caching* 1 perpage* 40 threads-perpage* 10)

(= maxend* nil cache-busters* '(perf p n next))

(mac newscache (name args time . body)
  (w/uniq gc
    `(let ,gc (cache {unless (some arg cache-busters*)
                       (* caching* ,time)}
                     (fn ,args
                       (tostring (w/me nil ,@body))))
       (def ,name ,args
         (if (me)
             (do ,@body)
             (pr (,gc ,@args)))))))


(newsop news () (newspage "news"))

(newsop ||   () (newspage ""))

;(newsop index.html () (newspage "index.html"))

(def news-feed-intro ()
  (tag (div id "feed-intro" class "feed-intro tn-intro-sleek")
    (tag (p class "feed-intro-desc")
      (tag (span class "feed-intro-copy")
        (pr "Track global markets at a glance, read opinion pieces from top financiers, and stay on top of macro events."))
      (when (no (me))
        (tag (span class "feed-vote-hint")
          (pr "<svg class=\"feed-vote-hint-ico\" width=\"11\" height=\"11\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M13.73 4a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z\"/></svg>No sign-in needed to upvote"))))
    (tag (div class "feed-mode-bar")
      (tag (div class "feed-mode-toggle" role "tablist")
        (tag (button id "feed-mode-all" class "feed-mode-btn is-active" type "button")
          (pr "All"))
        (tag (button id "feed-mode-macro" class "feed-mode-btn" type "button")
          (pr "Macro"))
        (tag (button id "feed-mode-opinions" class "feed-mode-btn" type "button")
          (pr "Opinions"))
        (tag (button id "feed-mode-technical" class "feed-mode-btn" type "button")
          (pr "Technical"))
        (tag (button id "feed-mode-company" class "feed-mode-btn" type "button")
          (pr "Company"))
        (tag (button id "feed-mode-podcasts" class "feed-mode-btn" type "button")
          (pr "Podcasts"))))
    (pr "<div id=\"universal-filter-shell\" class=\"uf-shell\">"
        "<div class=\"uf-bar\">"
          "<div id=\"uf-search-wrap\" class=\"uf-search-wrap\" role=\"search\" aria-label=\"Search stories\">"
            "<svg class=\"uf-ico\" width=\"14\" height=\"14\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.1\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><circle cx=\"11\" cy=\"11\" r=\"8\"/><path d=\"m21 21-4.3-4.3\"/></svg>"
            "<div id=\"uf-bar-tokens\" class=\"uf-bar-tokens is-empty\"></div>"
            "<input id=\"uf-search\" type=\"search\" class=\"uf-input\" placeholder=\"Search stories, tickers, companies, sources… (/)\" autocomplete=\"off\">"
            "<button id=\"uf-bar-clear\" type=\"button\" class=\"uf-bar-clear noshow\" title=\"Clear all filters\">Clear</button>"
          "</div>"
          "<button id=\"uf-sort-new\" type=\"button\" class=\"uf-toggle-btn uf-sort-btn\" aria-pressed=\"false\" title=\"Sort newest first\">"
            "<svg class=\"uf-ico\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.1\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><circle cx=\"12\" cy=\"12\" r=\"10\"/><polyline points=\"12 6 12 12 16 14\"/></svg>"
            "<span>New</span>"
          "</button>"
          "<button id=\"uf-toggle\" type=\"button\" class=\"uf-toggle-btn\" aria-expanded=\"false\" aria-controls=\"uf-drawer\">"
            "<svg class=\"uf-ico\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.1\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><line x1=\"21\" x2=\"14\" y1=\"4\" y2=\"4\"/><line x1=\"10\" x2=\"3\" y1=\"4\" y2=\"4\"/><line x1=\"21\" x2=\"12\" y1=\"12\" y2=\"12\"/><line x1=\"8\" x2=\"3\" y1=\"12\" y2=\"12\"/><line x1=\"21\" x2=\"16\" y1=\"20\" y2=\"20\"/><line x1=\"12\" x2=\"3\" y1=\"20\" y2=\"20\"/><line x1=\"14\" x2=\"14\" y1=\"2\" y2=\"6\"/><line x1=\"8\" x2=\"8\" y1=\"10\" y2=\"14\"/><line x1=\"16\" x2=\"16\" y1=\"18\" y2=\"22\"/></svg>"
            "<span>Filters</span>"
            "<span id=\"uf-badge\" class=\"uf-badge noshow\">0</span>"
            "<span class=\"uf-caret\" aria-hidden=\"true\">▾</span>"
          "</button>"
        "</div>"
        "<div id=\"uf-active\" class=\"uf-active noshow\"></div>"
        "<div id=\"uf-drawer\" class=\"uf-drawer noshow\">"
          "<div id=\"uf-drawer-stage\" class=\"uf-drawer-stage\"></div>"
          "<div class=\"uf-drawer-foot\">"
            "<span id=\"uf-drawer-count\" class=\"uf-drawer-count\">Filter across all boards</span>"
            "<div class=\"uf-drawer-actions\">"
              "<button id=\"uf-reset\" type=\"button\" class=\"uf-btn-ghost\">Reset</button>"
              "<button id=\"uf-done\" type=\"button\" class=\"uf-btn-primary\">Done</button>"
            "</div>"
          "</div>"
        "</div>"
        "</div>")))

(newscache newspage (whence) 90
  (w/the listpage-body
         (and (in whence "news" "")
              (fn () (news-feed-intro)))
    (w/the listpage-foot
           (and (in whence "news" "")
                (fn () (latest-home-stories-section)))
      (listpage (msec) (home-stories maxend*) nil nil
                (pageurl whence) t
                [pageurl whence (+ (curpage) 1)]))))

(def listpage (t1 items label title (o url label) (o number t) (o moreurl) (o perpage perpage*))
  (hook 'listpage)
  (longpage t1 nil label title url
    (aif (the listpage-body) (it))
    (when items
      (display-items items label title url number moreurl perpage))
    (aif (the listpage-foot) (it))))

(def paginated (display items label title (o url label) (o number t) (o moreurl) (o perpage perpage*) (o colspan 2))
  (let (start end numstart items) (paginate items perpage)
    (display-page display items label title url start end number moreurl numstart colspan)))

(def display-items (items label title whence (o number t) (o moreurl) (o perpage perpage*))
  (paginated (fn (n i whence (o inlist))
               (display-item n i whence inlist)
               (spacerow (if (acomment i) 15 5) "spacer"))
             items label title whence number moreurl perpage))

(def curpage ()
  (or (safe-posint arg!p) 1))

(def cur-n ()
  (or (safe-posint arg!n) 1))

(def pageurl (whence (o p (curpage)) (o n (cur-n)))
  (whenceurl whence nil
             (if (> n 1) n)
             (if (> p 1) (string p))))

(def nexturl (whence (o next arg!next) (o n (cur-n)))
  (whenceurl whence
             (only&string next)
             (if (only&> n 1) (string n))
             nil))

(def whenceurl (whence (o next arg!next) (o n arg!n) (o p arg!p))
  (let sep (if (pos #\? whence) #\& #\?)
    (if p
         (string whence sep "p=" (urlencode:string p))
        next
         (string whence sep "next=" (urlencode:string next)
                 (if n (string "&n=" (urlencode:string n))))
         whence)))

; Returns (start end numstart items): start/end are the index window into
; items for the page, numstart is the rank to show for the first item.
; ?p=N gives a page-numbered window; ?next=ID[&n=N] is an item cursor (used
; by newest/from) that keeps items from the matching item onward.

(def paginate (items perpage)
  (aif (safe-posint arg!p)
       (with (start (* (- it 1) perpage)
               end   (* it perpage))
          (list start end (+ start 1) items))
       (safe-id arg!next)
        (aif (pos [is _!id it] items)
             (list it (+ it perpage) (cur-n) items)
             (list 0 perpage (cur-n) items))
        (list 0 perpage (cur-n) items)))


(newsop newest () (newestpage))

; Note: dead/deleted items will persist for the remaining life of the 
; cached page.  If this were a prob, could make deletion clear caches.

(newscache newestpage () 40
  (listpage (msec) (newstories) "new" "New Links"
            (nexturl "newest") t
            [nexturl "newest" _ (+ (cur-n) perpage*)]))

(def newstories ((o n maxend*))
  ; Market-backlog stories use synthetic negative ids, so id order is not
  ; publication order. Keep newest and the homepage preview on one timestamp
  ; ordered source, while preserving the existing visibility rules.
  (retrieve n shown (sort (compare > !time) stories*)))

;(def newstories ((o n maxend*) (o consider 2000))
;  (rank-stories n consider !time shown))


(newsop best () (bestpage))

(newscache bestpage () (* 1000 sec*)
  (listpage (msec) (beststories) "best" "Top Links"
            (pageurl "best") t
            [pageurl "best" (+ (curpage) 1)]))

; As no of stories gets huge, could test visibility in fn sent to best.

(def beststories ((o n maxend*))
  (bestn n (compare > realscore) (visible stories*)))


(newsop noobstories () (noobspage stories* "noobstories"))
(newsop noobcomments () (noobspage comments* "noobcomments"))

(def noobspage (source whence)
  (listpage (msec) (noobs maxend* source) whence "New Accounts"
            (nexturl whence) nil
            [nexturl whence _]))

(def noobs (n source)
  (retrieve n cansee&bynoob source))

(newsop show () (showpage))

(newscache showpage () (* 1 min*)
  (listpage (msec) (showstories) "show" "Show"
            (pageurl "show") t
            [pageurl "show" (+ (curpage) 1)]))

(def showstories ((o n maxend*))
  (retrieve n shown&ashow stories*))

(def ashow (i)
  (headmatch "Show HN" i!title))

(mac margin args
  (tostring
    (each (kind val) (pair args)
      (pr "margin-" kind ":" val ";"))))

(newsop from (site kind next)
  (with (stories  (items-from site metastory)
         comments (items-from site acomment))
    (w/the listpage-body
           {tag (div style (margin left 36px top 6px bottom 12px))
             (w/bars
               (link (plural (len stories) "submission")
                     (fromurl site nil "story"))
               (link (plural (len comments) "comment")
                     (fromurl site nil "comment")))}
      (let kind (saferead (or kind "story"))
        (listpage (pagems)
                  (case kind
                    story   stories
                    comment comments)
                  "from"
                  (string (when (is kind 'story)
                            "Submissions from ")
                          site)
                  (fromurl site) nil
                  [fromurl site _])))))

(def fromurl (site (o next arg!next) (o kind arg!kind))
  (whenceurl
    (string "from?" (if site "site=") (only&urlencode site)
            (if (or kind next) "&kind=@(or kind "story")"))
    (only&string next)))

(def items-from (site test)
  (visible (keep test (map item (sitename->items* site)))))


(newsop bestcomments () (bestcpage))

(newscache bestcpage () 1000
  (listpage (msec) (bestcomments maxend*)
            "best comments" "Best Comments"
            (pageurl "bestcomments") nil
            [pageurl "bestcomments" (+ (curpage) 1)]))

(def bestcomments (n)
  (bestn n (compare > realscore) (visible comments*)))


(newsop lists ()
  (longpage (msec) nil "lists" "Lists" "lists"
    (sptab
      (row (link "best")         "Highest voted recent links")
      (row (link "bestcomments") "Highest voted recent comments")
      (row (link "active")       "Most active current discussions")
      (row (link "contro")       "Most controversial current discussions")
      (row (link "noobstories")  "Submissions from new accounts")
      (row (link "noobcomments") "Comments from new accounts")
      (row (link "leaders")      "Users with most karma")
      (row (link "topcolors")    (topcolors-label))
      (when (editor)
        (spacerow 10)
        (row (prbold "Editor links"))
        (map [row:link _] '(flagged killed)))
      (when (admin)
        (spacerow 10)
        (row (prbold "Admin links"))
        (map [row:link _] '(optimes editors topips spurned badlogins
                            goodlogins badguys badsites badips)))
      (hook 'listspage))))

(def topcolors-label ()
  (pr "A sampler of top colors chosen by active users"))


; Upvoted page

(def voted-items (test (t user me))
  (keep (andf test [cansee _ user])
        (map item (keys:votes user))))

(def upvoted-url (user (o comments))
  (string "upvoted?id=" user (if comments "&comments=t")))

(newsop upvoted (id comments) 
  (if (only&profile id)
      (upvoted-page id (in comments "t" "T"))
      (pr "No such user.")))

(def upvoted-page (user comments)
  (if (or (me user) (admin))
      (with (items (sort (compare < item-age)
                         (voted-items (if comments acomment metastory) user))
             title (if (~me user)
                        "@{user}'s upvoted @(if comments 'comments 'submissions)"
                        "Upvoted @(if comments 'comments 'submissions)"))
        (listpage (pagems) items "upvoted" title
                  (nexturl (upvoted-url user comments)) (no comments)
                  [nexturl (upvoted-url user comments) _
                           (unless comments (+ (cur-n) perpage*))]))
      (pr "Can't display that.")))


; Favorites

(def favorite-items (test (t user me))
  (keep test (keep [cansee _ user] (map item (uvar user favorites)))))

(def favorites-url (user (o comments))
  (string "favorites?id=" user (if comments "&comments=t")))

(newsop favorites (id comments) 
  (if (profile id)
      (favorites-page id (in comments "t" "T"))
      (pr "No such user.")))

(def favorites-page (user comments)
  (with (items (favorite-items (if comments acomment metastory) user)
         title "@{user}'s favorites")
    (w/the listpage-body
           {tag (div style "margin-left:14px; margin-top:6px; margin-bottom:12px")
             (w/bars
               (link "submissions" (favorites-url user))
               (link "comments" (favorites-url user t)))
             (unless items
               (para (string user " hasn't added any favorite "
                             (if comments 'comments 'submissions) " yet."))
               (para "To add one to your own favorites, click on its timestamp"
                     " to go to its page, then click 'favorite' at the top."))}
      (listpage (pagems) items "favorites" title
                (nexturl (favorites-url user comments)) (no comments)
                [nexturl (favorites-url user comments) _
                         (unless comments (+ (cur-n) perpage*))]))))

(def fave-url (id (o auth arg!auth) (o un (in arg!un "t" "T")))
  (or= auth (auth-for (or (me) "") id))
  (string "fave?id=" (urlencode:string id)
          (if un "&un=t")
          (if auth (string "&auth=" (urlencode auth)))))

; The (good-auth "" id auth) branch lets a favorite survive logging in:
; the logged-out "favorite" link carries an auth token bound to "" (no
; user), so after the login redirect the fave still goes through.  That
; "" token is the same for every logged-out visitor, so it's effectively
; public and lets an attacker CSRF a logged-in user into favoriting an
; arbitrary item.  We accept that intentionally: favoriting is a benign,
; public, easily-undone action, and keeping fave-on-login is worth it.

(newsopr fave (id auth)
  (let i (safe-item id)
    (if (~me)
         (string "login?goto=" (urlencode (fave-url id auth)))
        (and i (or (good-auth (me) id auth)
                   (good-auth  ""  id auth))) ; "" = fave on login (see above)
         (do (set-favorite (me) id)
             (favorites-url (me) (acomment i)))
         (favorites-url (me)))))

(def set-favorite (user id (o un (in arg!un "t" "T")))
  (aand (safe-id id)
        (do (= (mem it (uvar user favorites)) (no un))
            (save-prof user))))


; Story Display

(def page-link-url (base p)
  (let clean (or (and (pos #\? base) (cut base 0 (pos #\? base))) base)
    (let root (if (blank clean) "/" clean)
      (let tab (and arg!tab (isa arg!tab 'string) (downcase (trim arg!tab)))
        (let keep-tab (and tab (~blank tab) (~is tab "all") (<= (len tab) 24))
          (if (and keep-tab (> p 1))
               (string root "?tab=" (urlencode tab) "&p=" p)
              keep-tab
               (string root "?tab=" (urlencode tab))
              (> p 1)
               (string root "?p=" p)
               root))))))

(def pagination-window (cur total)
  (if (<= total 7)
      (range 1 total)
      (let pts (dedup (sort < (keep [and (>= _ 1) (<= _ total)]
                                    (list 1 2 (- cur 1) cur (+ cur 1) (- total 1) total))))
        (accum add-tok
          (let prev nil
            (each p pts
              (when (and prev (> (- p prev) 1))
                (add-tok 'gap))
              (add-tok p)
              (= prev p)))))))

(def render-feed-pagination (total per cur base)
  (let pages (max 1 (trunc (/ (+ total (- per 1)) per)))
    (when (> pages 1)
      (let curp (min pages (max 1 cur))
        (let start (+ 1 (* (- curp 1) per))
          (let stop (min total (* curp per))
            (pr "<nav class=\"feed-pagination\" aria-label=\"Article pagination\">")
            (pr "<div class=\"feed-pag-controls\">")
            (if (> curp 1)
                (pr "<a class=\"feed-pag-btn is-nav\" href=\"" (page-link-url base (- curp 1)) "\" rel=\"prev\"><svg width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m15 18-6-6 6-6\"/></svg><span>Prev</span></a>")
                (pr "<span class=\"feed-pag-btn is-nav is-disabled\" aria-disabled=\"true\"><svg width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m15 18-6-6 6-6\"/></svg><span>Prev</span></span>"))
            (each tok (pagination-window curp pages)
              (if (is tok 'gap)
                  (pr "<span class=\"feed-pag-gap\" aria-hidden=\"true\">…</span>")
                  (is tok curp)
                  (pr "<span class=\"feed-pag-btn is-page is-active\" aria-current=\"page\">" tok "</span>")
                  (pr "<a class=\"feed-pag-btn is-page\" href=\"" (page-link-url base tok) "\">" tok "</a>")))
            (if (< curp pages)
                (pr "<a class=\"feed-pag-btn is-nav\" href=\"" (page-link-url base (+ curp 1)) "\" rel=\"next\"><span>Next</span><svg width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m9 18 6-6-6-6\"/></svg></a>")
                (pr "<span class=\"feed-pag-btn is-nav is-disabled\" aria-disabled=\"true\"><span>Next</span><svg width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m9 18 6-6-6-6\"/></svg></span>"))
            (pr "</div>")
            (pr "<span class=\"feed-pag-meta\">" start "–" stop " of " total "</span>")
            (pr "</nav>")))))))

(def display-page (display items label title whence
                   (o start 0) (o end perpage*) (o number)
                   (o moreurl) (o numstart (+ start 1)) (o colspan 2))
  (zerotable
    (let n (- numstart 1)
      (each i (cut items start end)
        (let rank (and number (++ n))
          (display rank i whence)
          (when (and rank (no label) (bound 'ad-feed-slot-row))
            (ad-feed-slot-row rank)))))
    (if (and end (or (no label) (in label "best" "show" "ask")) (> (len items) perpage*))
        (do (spacerow 10 "morespace")
            (tr (tag (td colspan (+ colspan 1) class "feed-pag-cell")
                  (render-feed-pagination (len items) perpage* (curpage) whence))))
        (when (and end (< end (len items)))
          (spacerow 10 "morespace")
          (tr (if (> colspan 0) (tag (td colspan colspan)))
              (tag (td class 'title)
                (morelink display-page
                          display items label title end (+ end perpage*)
                          number moreurl (+ numstart perpage*) colspan)))))))

; This code is inevitably complex because the More fn needs to know 
; its own fnid in order to supply a correct whence arg to stuff on 
; the page it generates, like logout and delete links.

(def morelink (f display items label title start end number moreurl . args)
  (tag (a href
          (if moreurl
              (moreurl (moreitem (items start)))
              (url-for
                (afnid {do (prn)
                           (let url (url-for it) ; it bound by afnid
                             (newslog 'more label)
                             (longpage (msec) nil label title url
                               (apply f display items label title url start
                                      end number moreurl args)))})))
          class 'morelink
          rel 'next)
    (pr "@(- (len items) start) More")))

(def moreitem (x)
  (if (isa!table x) x!id x))

(def lucide-triangle-svg ()
  (pr "<svg class=\"feed-stub-ico\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M13.73 4a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z\"/></svg>"))

(def story-favicon-html (url)
  (let site (sitename url)
    (let ch (if (and site (> (len site) 0)) (upcase (string (site 0))) "T")
      (pr "<span class=\"feed-fav\" aria-hidden=\"true\"><span class=\"feed-fav-fb\">")
      (presc ch)
      (pr "</span>")
      (when site
        (pr "<img src=\"https://www.google.com/s2/favicons?domain=")
        (pr (urlencode site))
        (pr "&sz=64\" alt=\"\" loading=\"lazy\" referrerpolicy=\"no-referrer\" onerror=\"this.style.display='none'\">"))
      (pr "</span>"))))

(def story-vote-stub (s whence)
  (let sc (if (cansee-score s) (scoreof s) nil)
    (if (author s)
        (tag (span class "feed-stub is-own" title "Your submission")
          (tag (span class "feed-stub-own") (pr "★"))
          (when sc (tag (span class "score feed-vote-count" id (+ "score_" s!id)) (pr sc))))
        (and (cansee s) (or (~me) (canvote s 'up t)))
        (let already (if (me) (voted s) (anon-voted s))
          (if already
              (tag (span id    (string 'up_ s!id)
                         class "vote-btn feed-stub is-voted is-static"
                         title "Upvoted"
                         aria-pressed "true")
                (lucide-triangle-svg)
                (when sc (tag (span class "score feed-vote-count" id (+ "score_" s!id)) (pr sc))))
              (tag (a id    (string 'up_ s!id)
                      class "clicky vote-btn feed-stub"
                      title "Upvote"
                      rel   "nofollow"
                      href  (vote-url s 'up whence))
                (lucide-triangle-svg)
                (when sc (tag (span class "score feed-vote-count" id (+ "score_" s!id)) (pr sc))))))
        (when sc
          (tag (span class "feed-stub is-static")
            (tag (span class "score feed-vote-count" id (+ "score_" s!id)) (pr sc)))))))

(def story-topic-tags (s)
  (let tags (or s!tags (and s!url (bound 'backlog-url-tags) (backlog-url-tags s!url)))
    (firstn 2 (keep [~mem _ '("macro" "opinion" "technical" "company" "podcast" "funding")] (or tags nil)))))

(def story-explainer-pill-html (s)
  (let expl (and s!url (bound 'backlog-url-explainer) (backlog-url-explainer s!url))
    (when (and expl (~blank expl))
      (pr "<a class=\"sdoc-explainer-pill\" href=\"")
      (presc (outbound-ref-url expl))
      (pr "\" target=\"_blank\" rel=\"noopener\" title=\"Read the visual SmallDocs explainer\">"
          "<svg class=\"sdoc-explainer-ico\" width=\"13\" height=\"13\" viewBox=\"0 0 32 32\" fill=\"none\" aria-hidden=\"true\">"
          "<rect x=\"2\" y=\"2\" width=\"28\" height=\"28\" rx=\"7\" fill=\"currentColor\" fill-opacity=\".14\"/>"
          "<rect x=\"2\" y=\"2\" width=\"28\" height=\"28\" rx=\"7\" stroke=\"currentColor\" stroke-width=\"2.4\"/>"
          "<path d=\"M9 11h14M9 16h11M9 21h8\" stroke=\"currentColor\" stroke-width=\"2.4\" stroke-linecap=\"round\"/>"
          "</svg>"
          "<span>SmallDocs explainer</span>"
          "<span class=\"sdoc-explainer-ext\" aria-hidden=\"true\">↗</span></a>"))))

(def story-topic-pills-html (s)
  (whenlet topics (story-topic-tags s)
    (pr "<span class=\"feed-topic-row\">")
    (each tname topics
      (pr "<button type=\"button\" class=\"feed-topic-pill\" data-uf-tag=\"")
      (presc tname)
      (pr "\" title=\"Filter by #")
      (presc tname)
      (pr "\">")
      (presc tname)
      (pr "</button>"))
    (pr "</span>")))

(def story-meta-col (s)
  (let syms (or s!symbols (and s!url (bound 'backlog-url-symbols) (backlog-url-symbols s!url)))
    (let tags (or s!tags (and s!url (bound 'backlog-url-tags) (backlog-url-tags s!url)))
      (let src (and s!url (bound 'backlog-url-source) (backlog-url-source s!url))
        (let site (sitename s!url)
          (let clean-src (and src (~is (downcase src) (downcase (or site ""))) src)
            (let topic-tag (car (story-topic-tags s))
              (let src-as-pill (and clean-src
                                    (no (mem "podcast" tags))
                                    (no (mem "technical" tags))
                                    (no (mem "opinion" tags))
                                    (no syms)
                                    (no (mem "macro" tags)))
                (tag (div class "feed-meta-col")
                  (if (mem "podcast" tags)
                      (pr "<button type=\"button\" class=\"feed-pill is-podcast is-clickable\" data-uf-board=\"podcasts\" title=\"View Podcasts board\">Podcast</button>")
                      (mem "technical" tags)
                      (pr "<button type=\"button\" class=\"feed-pill is-technical is-clickable\" data-uf-board=\"technical\" title=\"View Technical board\">Technical</button>")
                      (mem "opinion" tags)
                      (pr "<button type=\"button\" class=\"feed-pill is-opinion is-clickable\" data-uf-board=\"opinions\" title=\"View Opinions board\">Opinion</button>")
                      syms
                      (do (pr "<button type=\"button\" class=\"feed-pill is-ticker\" data-ticker=\"")
                          (presc (car syms))
                          (pr "\" title=\"Open ")
                          (presc (car syms))
                          (pr " in Markets\">")
                          (presc (car syms))
                          (pr "</button>"))
                      (mem "macro" tags)
                      (pr "<button type=\"button\" class=\"feed-pill is-macro is-clickable\" data-uf-board=\"macro\" title=\"View Macro board\">Macro</button>")
                      clean-src
                      (do (pr "<button type=\"button\" class=\"feed-pill is-source is-clickable\" data-uf-source=\"")
                          (presc clean-src)
                          (pr "\" title=\"Filter by ")
                          (presc clean-src)
                          (pr "\">")
                          (presc clean-src)
                          (pr "</button>"))
                      (pr "<button type=\"button\" class=\"feed-pill is-macro is-clickable\" data-uf-board=\"macro\" title=\"View Macro board\">Macro</button>"))
                  (tag (div class "feed-meta-bot")
                    (if (and syms (cdr syms) (no (mem "podcast" tags)) (no (mem "opinion" tags)) (no (mem "technical" tags)))
                        (do (pr "<button type=\"button\" class=\"feed-meta-sub is-ticker-link\" data-ticker=\"")
                            (presc (cadr syms))
                            (pr "\" title=\"Open ")
                            (presc (cadr syms))
                            (pr " in Markets\">")
                            (presc (cadr syms))
                            (pr "</button>"))
                        (and clean-src (no src-as-pill))
                        (do (pr "<button type=\"button\" class=\"feed-meta-sub is-clickable\" data-uf-source=\"")
                            (presc clean-src)
                            (pr "\" title=\"Filter by ")
                            (presc clean-src)
                            (pr "\">")
                            (presc clean-src)
                            (pr "</button>"))
                        topic-tag
                        (do (pr "<button type=\"button\" class=\"feed-meta-sub is-clickable\" data-uf-tag=\"")
                            (presc topic-tag)
                            (pr "\" title=\"Filter by #")
                            (presc topic-tag)
                            (pr "\">")
                            (presc topic-tag)
                            (pr "</button>"))
                        (and (cansee s) (~is (by s) "marketbot"))
                        (tag (span class "feed-meta-sub") (userlink (by s)))
                        (no src-as-pill)
                        (tag (span class "feed-meta-sub") (pr (if syms "Equity" "Markets"))))
                    (tag (span class "age feed-meta-age" title (text-time s!time))
                      (link (short-age:item-age s) (item-or-hn-url s!id)))))))))))))

(def story-comment-link (s)
  (when (and (cansee s) (in s!type 'story 'poll))
    (let n (w/loading-items (- (visible-family s) 1))
      (let lbl (if (> n 0) (plural n "comment" "s" " ") "Comments")
        (pr "<a class=\"feed-foot-link feed-comment-btn\" href=\"")
        (presc (item-or-hn-url s!id))
        (pr "\" title=\"")
        (presc lbl)
        (pr "\" aria-label=\"")
        (presc lbl)
        (pr "\"><svg class=\"feed-ico-svg\" width=\"13.5\" height=\"13.5\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M7.9 20A9 9 0 1 0 4 16.1L2 22Z\"/></svg>")
        (when (> n 0)
          (pr "<span class=\"feed-act-cnt\">")
          (pr n)
          (pr "</span>"))
        (pr "</a>")))))

(def display-story (i s whence)
  (w/the story s
    (when (cansee|!kids s)
      (tag (tr class "athing submission" id s!id)
        (tag (td colspan 3 class "feed-card-cell")
          (tag (article class "feed-card")
            (story-vote-stub s whence)
            (tag (div class "feed-card-inner")
              (tag (div class "feed-body")
                (tag (div class "feed-content")
                  (tag (div class "feed-hl titleline")
                    (if (cansee s)
                        (do (deadmark s) (titlelink s s!url))
                        (pr (pseudo-text s))))
                  (tag (div class "feed-foot subline")
                    (story-favicon-html s!url)
                    (hook 'itemline s)
                    (let site (sitename s!url)
                      (when site
                        (tag (span class "feed-foot-domain")
                          (if (admin)
                              (w/rlink (do (set-site-ban site
                                                         (case (car (banned-sites* site))
                                                           nil    'ignore
                                                           ignore 'kill
                                                           kill   nil))
                                           whence)
                                (let ban (car (banned-sites* site))
                                  (tag-if ban (font color (case ban
                                                            ignore darkred
                                                            kill   darkblue))
                                    (presc site))))
                              (fromlink s)))
                        (tag (span class "feed-dot") (pr " · "))))
                    (story-comment-link s)
                    (story-explainer-pill-html s)
                    (story-topic-pills-html s)
                    (unvotelink s whence)
                    (unless i (editlink s))
                    (favelink s)
                    (when (apoll s) (addoptlink s))
                    (killlink s whence)
                    (blastlink s whence)
                    (blastlink s whence t)
                    (deletelink s whence)
                    (unless (blank s!text) (linkslink s whence)))))
              (story-meta-col s))))))))

(def fromlink (s)
  (unless (blank s!url)
    (if (admin) (pr bar*))
    (let site (sitename s!url)
      (link (if (admin) "from" (ellipsize site 40))
            (+ "from?site=" site)))))

(def display-item-number (i)
  (tag (td class "rank-cell")))

(= follow-threshold* 5)

(def titleline (s url whence)
  (tag (td class 'title)
    (if (cansee s)
        (spanclass titleline
          (deadmark s)
          (titlelink s url)
          (awhen (sitename url)
            (tag (span class "sitebit comhead")
              (pr " (" )
              (if (admin)
                  (w/rlink (do (set-site-ban it
                                             (case (car (banned-sites* it))
                                               nil    'ignore
                                               ignore 'kill
                                               kill   nil))
                               whence)
                    (let ban (car (banned-sites* it))
                      (tag-if ban (font color (case ban
                                                ignore darkred
                                                kill   darkblue))
                        (spanclass sitestr (pr it)))))
                  (spanclass sitestr (fromlink s)))
              (pr ") "))))
        (pr (pseudo-text s)))))

(= ref-source-host* "tradernews.fyi")

(def outbound-ref-url (url)
  (if (or (no url)
          (no (isa url 'string))
          (no (or (headmatch "http://" url) (headmatch "https://" url))))
      url
      (let low (downcase url)
        (if (or (posmatch "utm_source=" low)
                (posmatch "x-amz-signature=" low)
                (posmatch "signature=" low)
                (posmatch "googleaccessid=" low)
                (posmatch "://venturenews.fyi" low)
                (posmatch "://www.venturenews.fyi" low)
                (posmatch "://tradernews.fyi" low)
                (posmatch "://www.tradernews.fyi" low)
                (posmatch "://mlnews.fyi" low)
                (posmatch "://www.mlnews.fyi" low)
                (posmatch "://f1news.fyi" low)
                (posmatch "://www.f1news.fyi" low)
                (posmatch "://allthenews.fyi" low)
                (posmatch "://www.allthenews.fyi" low)
                (posmatch "://x.com/intent/" low)
                (posmatch "://twitter.com/intent/" low))
            url
            (withs (hpos (pos #\# url)
                    base (if hpos (cut url 0 hpos) url)
                    frag (if hpos (cut url hpos) "")
                    hasq (pos #\? base)
                    host-start (if (headmatch "https://" base) 8 7)
                    need-slash (and (no hasq)
                                    (> (len base) host-start)
                                    (no (pos #\/ (cut base host-start))))
                    sep  (if (no hasq)
                             (if need-slash "/?" "?")
                             (in (base (- (len base) 1)) #\? #\&)
                             ""
                             "&"))
              (string base sep "utm_source=" ref-source-host* frag))))))

(def clean-broadcaster-name (raw)
  (when (and raw (~blank raw))
    (let s (trim raw)
      (aif (posmatch " (" s)
        (let tail (downcase (cut s it))
          (when (or (posmatch "youtube" tail)
                    (posmatch "apple" tail)
                    (posmatch "spotify" tail)
                    (posmatch "podcast" tail)
                    (posmatch "video" tail)
                    (posmatch "audio" tail))
            (= s (trim (cut s 0 it))))))
      (let low (downcase s)
        (unless (or (blank s)
                    (in low "podcast" "podcasts" "episode" "video" "youtube"
                            "apple podcasts" "spotify" "substack" "medium"
                            "ml news" "trader news" "venture news" "startup" "essay"))
          s)))))

(def generic-broadcaster-host (site)
  (when site
    (in (downcase site)
        "youtube.com" "youtu.be" "podcasts.apple.com" "open.spotify.com"
        "spotify.com" "overcast.fm" "pocketcasts.com" "transistor.fm"
        "simplecast.com" "megaphone.fm" "omny.fm" "anchor.fm"
        "vimeo.com" "medium.com" "substack.com")))

(def story-title-prefix (s)
  (let tags (or s!tags (and s!url (bound 'backlog-url-tags) (backlog-url-tags s!url)))
    (let site (sitename s!url)
      (when (or (mem "podcast" tags) (generic-broadcaster-host site))
        (let raw-src (and s!url (bound 'backlog-url-source) (backlog-url-source s!url))
          (whenlet b (clean-broadcaster-name raw-src)
            (let tl (downcase (or s!title ""))
              (let bl (downcase b)
                (let firstw (car (tokens bl))
                  (unless (or (posmatch bl tl)
                              (and firstw (>= (len firstw) 5) (headmatch firstw tl)))
                    b))))))))))

(def titlelink (s url)
  (let toself (blank url)
    (tag (a href   (if toself
                        (item-url s!id)
                       (or (live s) (author s) (editor))
                        (outbound-ref-url url)
                        nil)
            target (unless toself "_blank")
            rel    (if toself
                        nil
                       (no (is s!ip "market-backlog"))
                        "nofollow ugc noopener"
                       (> (realscore s) follow-threshold*)
                        "noopener"
                        "nofollow noopener"))
      (whenlet pfx (story-title-prefix s)
        (presc pfx)
        (pr ": "))
      (presc s!title))))
      
(def pseudo-text (i)
  (if (redacted i) "[redacted]"
      (deleted i) "[deleted]"
      (flagged i) "[flagged]"
      (delayed i) "[delayed]"
                  "[dead]"))

(def deadmark (i)
  (when (flagged i)
    (pr " [flagged] "))
  (when (dupe i)
    (pr " [dupe] "))
  (when (and (dead i) (seesdead))
    (pr " [dead] "))
  (when (and (deleted i) (admin))
    (pr " [deleted] "))
  (when (and (redacted i) (or (author i) (admin)))
    ; redacted items are viewable by its author and admins, so display
    ; a mark to signal to them that no one else can see it.
    (pr " [redacted] ")))

(= downvote-threshold* 0 downvote-time* (* 1 day*))

(= votewid* 14)
      
(def votelinks (i whence (o downtoo))
  (center
    (if (author i)
         (do (fontcolor orange (pr "*"))
             (br)
             (hspace votewid*))
        ; Render arrows for logged-out viewers (click -> login) and for
        ; logged-in users who could vote here, ignoring whether they've
        ; already voted (canvote ... t).  When they have voted, votelink
        ; adds nosee so the arrows are present but hidden, letting hn.js
        ; un-hide them on unvote.
        (and (cansee i) (or (~me) (canvote i 'up t)))
         (do (votelink i whence 'up)
             (if (and downtoo
                      (or (admin)
                          (< (item-age i) (/ downvote-time* min*)))
                      (canvote i 'down t))
                 (votelink i whence 'down)
                 ; don't understand why needed, but is, or a new
                 ; page is generated on voting
                 (tag (span id (+ "down_" i!id)))))
        (hspace votewid*))))

(= anon-votes-file* (+ newsdir* "anon-votes"))
(disktable anon-votes* anon-votes-file*)
(or= anon-vote-lock* (make-lock 11 "anon-vote")
     anon-ip-votes* (table))

(def good-anon-token (tok)
  (and (isa tok 'string)
       (<= 16 (len tok) 48)
       (all alphadig tok)))

(def anon-voter-token ((t req))
  (when req
    (let tok (alref req!cooks "tn_voter")
      (if (good-anon-token tok) tok nil))))

(def set-anon-voter-cookie (tok)
  (prheader "Set-Cookie"
            "tn_voter=" tok
            "; Path=/; Max-Age=31536000; SameSite=Lax; HttpOnly"
            (if (begins (string site-url*) "https://") "; Secure" "")))

(def anon-voted (i)
  (and (no (me))
       (whenlet tok (anon-voter-token)
         (mem i!id (anon-votes* tok)))))

(def vote-bot-ua? (ua)
  (and (isa ua 'string)
       (let low (downcase ua)
         (some [findsubseq _ low]
               '("bot" "crawler" "spider" "slurp" "curl/" "wget/" "python-"
                 "headless" "bytespider" "gptbot" "claudebot" "bingpreview"
                 "facebookexternalhit" "semrush" "ahrefs" "mj12bot" "dotbot"
                 "yandex" "baidu" "petalbot" "applebot" "duckduckbot")))))

(def anon-vote-allowed? ((o is-js t))
  (and (is (the request-method) 'post)
       is-js
       (no (vote-bot-ua? (the visitor-agent)))))

(def anon-voter-ip ()
  (or (the visitor-ip) (ip)))

(= upvote-points*     1
   click-points*      1
   upvote-rank-bonus* 3)

(= click-votes-file* (+ newsdir* "click-votes"))
(disktable click-votes* click-votes-file*)
(or= click-vote-lock* (make-lock 11 "click-vote")
     click-ip-votes* (table))

(def anon-vote-for (i)
  (w/lock anon-vote-lock*
    (when (news-type&live i)
      (let tok (or (anon-voter-token)
                   (let fresh (rand-string 24)
                     (set-anon-voter-cookie fresh)
                     fresh))
        (let voter-ip (anon-voter-ip)
          (unless (or (mem i!id (anon-votes* tok))
                      (and voter-ip (mem i!id (anon-ip-votes* voter-ip))))
            (++ i!score upvote-points*)
            (when (is i!type 'story)
              (= i!upvotes (+ (or i!upvotes 0) 1)))
            (metastory&adjust-rank i)
            (save-item i)
            (pushnew i!id (anon-votes* tok))
            (todisk anon-votes*)
            (when voter-ip
              (pushnew i!id (anon-ip-votes* voter-ip)))
            (uncache-comment i!id)))))))

(def anon-unvote-for (i)
  (w/lock anon-vote-lock*
    (when (news-type&live i)
      (whenlet tok (anon-voter-token)
        (when (mem i!id (anon-votes* tok))
          (= i!score (max 0 (- i!score upvote-points*)))
          (when (is i!type 'story)
            (= i!upvotes (max 0 (- (or i!upvotes 0) 1))))
          (metastory&adjust-rank i)
          (save-item i)
          (pull i!id (anon-votes* tok))
          (todisk anon-votes*)
          (whenlet voter-ip (anon-voter-ip)
            (pull i!id (anon-ip-votes* voter-ip)))
          (uncache-comment i!id))))))

(def record-story-click (i)
  (w/lock click-vote-lock*
    (when (and (is i!type 'story) (live i))
      (let tok (or (and (me) (string "u:" (me)))
                   (anon-voter-token)
                   (let fresh (rand-string 24)
                     (set-anon-voter-cookie fresh)
                     fresh))
        (let voter-ip (anon-voter-ip)
          (unless (or (mem i!id (click-votes* tok))
                      (and voter-ip (mem i!id (click-ip-votes* voter-ip))))
            (++ i!score click-points*)
            (metastory&adjust-rank i)
            (save-item i)
            (pushnew i!id (click-votes* tok))
            (todisk click-votes*)
            (when voter-ip
              (pushnew i!id (click-ip-votes* voter-ip)))
            (uncache-comment i!id)))))))

(def voted (i)
  (aif (votes) (it i!id)))

(defplace voted (i (o u '(me)))
  `((votes* ,u) (,i 'id)))

; could memoize votelink more, esp for non-logged in users,
; since only uparrow is shown; could straight memoize

; redefined later (identically) so the outs catch new vals of up-url, etc.

(def votelink (i whence dir)
  (let canclick (or (me) (is dir 'up))
    (let already (if (me) (voted i) (and (is dir 'up) (anon-voted i)))
      (if (and already (is dir 'up))
          (tag (span id    (if canclick (string dir '_ i!id))
                     class "vote-btn is-voted is-static"
                     title "Upvoted"
                     aria-pressed "true")
            (pr (com (tostring (tag (div class "votearrow" title "upvoted"))))))
          (tag (a id    (if canclick (string dir '_ i!id))
                  class (if canclick
                            (if (is dir 'up)
                                "clicky vote-btn"
                                (string 'clicky (if already " nosee"))))
                  rel   "nofollow"
                  href  (vote-url i dir whence))
            (if (is dir 'up)
                (pr (com (tostring (tag (div class "votearrow"           title "upvote")))))
                (pr (com (tostring (tag (div class "votearrow rotate180" title "downvote")))))))))))

; hn.js reads id/how/auth/goto from the vote link's href.

(def vote-url (i dir whence)
  (+ "vote?id=" i!id
     "&how=" dir
     (aif (me) (+ "&auth=" (auth-for it i!id)))
     "&goto=" (urlencode (string whence (if (begins whence "item")
                                            (string "#" i!id))))))

; Not much stricter than whether to generate the arrow.  Further tests 
; applied in vote-for.

(def canvote (i dir (o ignore-voted))
  (and (me)
       (news-type&live i)
       (or ignore-voted (~voted i))
       (or (is dir 'up)
           (and (acomment i)
                (> (karma) downvote-threshold*)
                (no (aand i!parent (author (item it))))))))

(def vote-json-response (i voted-flag)
  (responding type-header*!json
    (prheader "Cache-Control" "no-store")
    (prn)
    (prjson (obj ok t id i!id score (scoreof i) voted (if voted-flag t 'false)))))

; Need the by argument or someone could trick logged in users into 
; voting something up by clicking on a link.  But a bad guy doesn't 
; know how to generate an auth arg that matches each user's cookie.

(newsopr vote (id how auth goto)
  (with (i      (safe-item id)
         how    (saferead how)
         whence (safe-goto goto)
         is-js  (is arg!js "t"))
    (if (no i)
         (flink {pr "No such item."})
        (no (in how 'up 'down))
         (if is-js (vote-json-response i (if user (voted i) (anon-voted i)))
             (flink {pr "Can't make that vote."}))
        (no user)
         (if (is how 'up)
              (if (anon-vote-allowed? is-js)
                  (do (anon-vote-for i)
                      (logvote i)
                      (if is-js (vote-json-response i t) whence))
                  (if is-js (vote-json-response i (anon-voted i)) whence))
              (flink
                {login-page 'both "You have to be logged in to downvote."
                            (list {do (newslog 'vote-login)
                                      (when (canvote i how)
                                        (vote-for i how)
                                        (logvote i))}
                                  whence)}))
        (~good-auth user i!id auth)
         (flink {pr "User mismatch."})
        (canvote i how)
         (do (vote-for i how)
             (logvote i)
             (if is-js (vote-json-response i (is how 'up)) whence))
         (if is-js (vote-json-response i (voted i))
             (flink {pr "Can't make that vote."})))))

(newsopr click (id)
  (with (i     (safe-item id)
         is-js (is arg!js "t"))
    (if (no i)
        (responding type-header*!json
          (prheader "Cache-Control" "no-store")
          (prn)
          (prjson (obj ok 'false)))
        (do (when (anon-vote-allowed? is-js)
              (record-story-click i))
            (vote-json-response i (if user (voted i) (anon-voted i)))))))


; Hiding.

; Lets a logged-in user remove items from their own listings without
; affecting anyone else.  The hidden ids live in the user's profile.

(def hidden (i (t user me))
  ; A stale login cookie can outlive a local profile file. Treat that user as
  ; having no hidden items instead of letting the homepage fail to render.
  (and user (profile user) (mem i!id (uvar user hidden))))

(def hide-item (i)
  (pushnew i!id my!hidden)
  (save-prof))

(def unhide-item (i)
  (pull i!id my!hidden)
  (save-prof))

(def hide-url (i un whence)
  (+ "hide?id=" i!id
     (if un "&un=t")
     (aif (me) (+ "&auth=" (auth-for it i!id)))
     "&goto=" (urlencode whence)))

(def hidelink (i whence)
  (when (and (me) (news-type i))
    (pr bar*)
    (with (label "@(if (hidden i) 'un-)hide"
           url (hide-url i (hidden i) whence))
      (if (in (op) "" "news" "newest")
          (clickylink label url "clicky hider" nil)
          (link label url)))))

(newsopr hide (id un auth goto)
  (when (good-auth user id)
    (whenlet i (safe-item id)
      (if (blank un)
          (hide-item i)
          (unhide-item i))))
  (safe-goto goto))

(newsopg hidden (id)
  (let subject (check id ~blank&goodname)
    (if (and subject (~me subject) (~admin))
        (pr "Can't display that.")
        (listpage (msec)
                  (only&hidden-items subject)
                  "hidden" "Hidden submissions"
                  (nexturl (hidden-url subject)) t
                  [nexturl (hidden-url subject) _
                           (+ (cur-n) perpage*)]))))

(def hidden-url ((t user me))
  (string "hidden" (if user "?id=") user))

(def hidden-items ((t user me))
  (rem no (map item (uvar user hidden))))


; snip-story backs the JS "hide" on listing pages (see hidestory /
; newstory in hn.js).  It hides the item, like the hide op, then returns
; a 2-element JSON array [html next] so the page can drop the hidden row
; and pull in one more item from the bottom: html is the rendered next
; story and next is the id of the story after it, for the morelink's
; cursor.  The link is the hide link with hide->snip-story, goto->onop.

(newsop snip-story (id auth onop next)
  (awhen (safe-item id)
    (when (and user (good-auth user it!id auth))
      (hide-item it)))
  (to-json (snip-pair onop next)))

; /newest is ordered by timestamp, so hn.js sends a next= item id: render the
; first visible story at/after it and return the id after that for the
; morelink's cursor.  /news (and root /) is ranked and shows the top
; perpage*; hn.js sends no cursor there, so once the item is hidden the
; story that refills the bottom is simply the one now at perpage*-1.  No
; new cursor is needed (the page-based morelink stays valid).

(def snip-pair (onop next)
  ; onop is the listing's whence; on a paginated page it carries a query
  ; string (e.g. "newest?next=12&n=3"), so match newest on its base op.
  ; newest is cursor-based, so it refills on any page.  The front page is
  ; page-based, so only its first page (exact "news"/"") can be refilled;
  ; deeper pages match nothing and safely no-op.
  (if (is (only&car:tokens onop #\?) "newest")
       (w/the op "newest"
         (whenlet n (safe-id next)
           (let items (newstories maxend*)
             (whenlet start (pos [is _!id n] items)
               (list (tostring (display-item 1 (items start) onop t))
                     (aand (items (+ start 1)) it!id))))))
      (in onop "news" "")
       (w/the op onop
         (whenlet s ((home-stories maxend*) (- perpage* 1))
           (list (tostring (display-item 1 s onop t)) nil)))))


(def cansee-score (i)
  (or (isnt i!type 'comment)
      (author i)
      (admin)))

(def itemline (i (o whence))
  (when (cansee-score i)
    (itemscore i)
    (pr " by "))
  (byline i whence))

(def itemscore (i)
  (tag (span class 'score id (+ "score_" i!id))
    (pr (plural (scoreof i) "point")))
  (hook 'itemscore i))

(def scoreof (i)
  (if (is i!type 'pollopt) (realscore i) i!score))

; redefined later

(def byline (i (o whence))
  (if (cansee i) (userlink (by i)))
  (pr " ")
  (agelink i)
  (pr " ")
  (unvotelink i whence))

(def user-url (user) (+ "user?id=" user))

(= show-avg* nil)

(def userlink (user (o show-avg t) (o show-noob t) (o id))
  (tag (a href (user-url user) class 'hnuser id id)
    (user-name user show-noob))
  (awhen (and show-avg* (admin) show-avg (uvar user avg))
    (pr " (@(num it 1 t t))")))

(def text-time1 (secs)
  (let (s m h D M Y) (map zeropad (timedate secs))
    (+ "" Y "-" M "-" D "T" h ":" m ":" s " " secs)))

; The pure version is dominated by the six zeropads, each allocating its
; own string, and then a fourteen-argument string append; agelink puts
; one of these in the title of every comment's timestamp.  ~2,'0D is
; zeropad's "at least two digits", so a four-digit year still prints in
; full.
;
; Worth only what an uncached render pays: with the comment cache doing
; its job a logged-out page never calls this at all (39.1ms either way),
; and the win shows up only on an admin or first view, where it is about
; 12ms of 100.  Cheapest thing here to give back if the CL is unwelcome.

#'(defun text-time-fast (year month day h m s secs)
    (format nil "~2,'0D-~2,'0D-~2,'0DT~2,'0D:~2,'0D:~2,'0D ~D"
            year month day h m s secs))

(def text-time (secs)
  (let (s m h D M Y) (timedate secs)
    (#'text-time-fast Y M D h m s secs)))

(def agelink (i)
  (tag (span class "age" title (text-time i!time))
    (link (text-age:item-age i) (item-or-hn-url i!id))))

(def unvotelink (i (o whence))
  nil)

(= noob-color* (color 60 150 60))

(def user-name (user (o show-noob t))
  (if (and (editor) (ignored user))
       (fontcolor darkred (pr user))
      (and (admin) (admin user))
       (fontcolor darkblue (pr user))
      (and (admin|member) (member&~me user))
       (fontcolor orange (pr user))
      (and show-noob (me) (noob user))
       (fontcolor noob-color* (pr user))
       (pr user))
  (pr (referral-stars user)))

(= show-threadavg* t)

(def commentlink (i)
  (when (cansee i)
    (pr bar*)
    (tag (a href (item-or-hn-url i!id))
      (let n (w/loading-items (- (visible-family i) 1))
        (if (> n 0)
            (do (pr (plural n "comment" "s" "&nbsp;"))
                (awhen (and show-threadavg* (admin) (threadavg i))
                  (pr " (avg: @(num it 2 t t))"))
                (awhen (and show-threadavg* (admin) (threadstd i))
                  (pr " (std: @(num it 2 t t))")))
            (pr "comments"))))))

(def visible-family (i (t user me))
  (+ (if (deleted i) 0 (~cansee i user) 0 1)
     (sum [visible-family _ user] (kids i))))

;(def threadavgs (i)
;  (map [or (uvar _ avg) 1]
;       (rem admin (dedup (map by (keep live (offspring i)))))))

;(def threadavg (i) (only&avg (threadavgs i)))
;(def threadstd (i) (only&std (threadavgs i)))

(def thread-comments (i)
  (rem admin:by (keep live (offspring i))))

(def threadavg (i) (only&avg (map !score (thread-comments i))))
(def threadstd (i) (only&std (map !score (thread-comments i))))

(= user-changetime* (* 2 hour*) editor-changetime* (* 1 day*))

(or= everchange* (table) noedit* (table))

(def canedit (i (t user me))
  (or (admin user)
      (and (~noedit* i!type)
           (editor user)
           (< (item-age i) (/ editor-changetime* min*)))
      (own-changeable-item i user)))

(def own-changeable-item (i (t user me))
  (and (author i user)
       (~mem 'locked i!keys)
       (~deleted i)
       (or (everchange* i!type)
           (< (item-age i) (/ user-changetime* min*)))))

(def editlink (i)
  (when (canedit i)
    (pr bar*)
    (link "edit" (edit-url i))))

(def favelink (i)
  (when (or (and (is (op) "item") (is arg!id (string i!id)))
            (and (is (op) "favorites") (me) (is arg!id (me))))
    (let un (and (me) (mem i!id my!favorites))
      (tag (span class "feed-fave-wrap")
        (tag (span class "feed-dot") (pr " · "))
        (link "@(if un 'un-)favorite"
              (fave-url i!id (auth-for (or (me) "") i!id) un))))))

(def addoptlink (p)
  (when (or (admin) (author p))
    (pr bar*)
    (onlink "add choice" (add-pollopt-page p))))

; reset later

(= flag-threshold* 0 flag-kill-threshold* 0 many-flags* 0)

; Un-flagging something doesn't unkill it, if it's now no longer
; over flag-kill-threshold.  Ok, since arbitrary threshold anyway.

(def flaglink (i whence)
  (when (and (me)
             (or (admin) (~author i))
             (or (admin) (> (karma) flag-threshold*)))
    (pr bar*)
    (w/rlink (do (if (admin)
                     (togglemem 'flagged i!keys)
                     (togglemem (me) i!flags))
                 (save-item i)
                 (when (and (~admin)
                            (~mem 'nokill i!keys)
                            (len> i!flags flag-kill-threshold*)
                            (< (realscore i) 10)
                            (~user-voted-for i admin))
                   (pushnew 'flagged i!keys)
                   (kill i 'flags))
                 whence)
      (let flag (if (admin) (flagged i) (mem (me) i!flags))
        (pr "@(if flag 'un)flag")))
    (when (and (admin) (len> i!flags many-flags*))
      (pr bar* (plural (len i!flags) "flag") " ")
      (w/rlink (do (togglemem 'nokill i!keys)
                   (save-item i)
                   whence)
        (pr (if (mem 'nokill i!keys) "un-notice" "noted"))))))

(def user-voted-for (i test)
  (find test:uid->user*:!2 i!votes))

(def announcelink (i whence)
  (when (editor)
    (pr bar*)
    (w/rlink (do (zap no (announcement i))
                 (save-item i)
                 whence)
      (pr "@(if (announcement i) 'un-)announce"))))

(def killlink (i whence)
  (when (admin)
    (pr bar*)
    (w/rlink (do (zap no (dead i))
                 (= (mem 'nokill i!keys) (~dead i))
                 (dead&log-kill i)
                 (save-item i)
                 whence)
      (pr "@(if (dead i) 'un)kill"))))

; "allow links" turns on clickable urls in story text.

(def nolinks (s)
  (~mem 'links s!keys))

(def linkslink (i whence)
  (when (admin)
    (pr bar*)
    (w/rlink (do (togglemem 'links i!keys)
                 (let md (unmarkdown i!text)
                   (= i!text (md-from-form md (nolinks i))))
                 (save-item i)
                 whence)
      (pr "@(if (nolinks i) 'allow 'disable) links"))))

; Blast kills the submission and bans the user.  Nuke also bans the 
; site, so that all future submitters will be ignored.  Does not ban 
; the ip address, but that will eventually get banned by maybe-ban-ip.

(def blastlink (i whence (o nuke))
  (when (and (admin) 
             (or (no nuke) (~empty i!url)))
    (pr bar*)
    (w/rlink (do (toggle-blast i nuke)
                 whence)
      (prt (if (ignored (by i)) "un-") (if nuke "nuke" "blast")))))

(def toggle-blast (i (o nuke))
  (if (ignored (by i))
      (do (wipe (dead i) (ignored (by i)))
          (awhen (and nuke (sitename i!url))
            (set-site-ban it nil)))
      (do (set (dead i))
          (ignore (by i) (if nuke 'nuke 'blast))
          (awhen (and nuke (sitename i!url))
            (set-site-ban it 'ignore))))
  (if (dead i) (log-kill i))
  (save-item i)
  (save-prof (by i)))

(def candelete (i (t user me))
  (or (admin user) (own-changeable-item i user)))

(def deletelink (i whence)
  (when (candelete i)
    (pr bar*)
    (link "@(if (deleted i) 'un)delete"
          (delete-url i!id whence))))

(def delete-url (id (o whence arg!goto))
  (string "delete-confirm?id=" (urlencode:string id)
          (if whence (string "&goto=" (urlencode whence)))))

(newsop delete-confirm (id goto)
  (let i (safe-item id)
    (if (only&candelete i)
        (del-confirm-page i goto)
        (prn "You can't delete that."))))

; Undeleting stories could cause a slight inconsistency. If a story
; linking to x gets deleted, another submission can take its place in
; url->story.  If the original is then undeleted, there will be two 
; stories with equal claim to be in url->story.  (The more recent will
; win because it happens to get loaded later.)  Not a big problem.

(def del-confirm-page (i whence)
  (minipage "Confirm"
    (tab
      (display-item nil i (delete-url i!id whence))
      (spacerow 20)
      (tr (tag (td colspan (if (acomment i) 1 2)))
          (td (item-form "xdelete" i!id whence
                (prn "Do you want this to @(if (deleted i) 'stay 'be) deleted?")
                (br2)
                (but "Yes" "d") (sp) (but "No" "d")))))))

(newsopr xdelete (id goto d)
  (when (good-auth user id)
    (whenlet i (safe-item id)
      (= (deleted i) (is d "Yes"))
      (save-item i)))
  (safe-goto goto))

(def logvote (story)
  (newslog 'vote (story 'id) (list (story 'title))))

(def text-date (secs)
  (let (s m h D M Y) (timedate secs)
    (let M (case M
             1 "Jan"   2 "Feb"  3 "March"
             4 "April" 5 "May"  6 "June"
             7 "July"  8 "Aug"  9 "Sept"
             10 "Oct"  11 "Nov" 12 "Dec"
             (err "Bad month number" M))
      (+ M " " D ", " Y))))

(def text-age (mins)
  (let secs (* min* mins)
    (tostring
      (if (>= secs year*) (pr "on " (text-date:since secs))
          (>= secs day*)  (pr (plural (trunc:/ secs day*)  "day")    " ago")
          (>= secs hour*) (pr (plural (trunc:/ secs hour*) "hour")   " ago")
                          (pr (plural (trunc:/ secs min*)  "minute") " ago")))))

(def short-age (mins)
  (let secs (* min* mins)
    (tostring
      (if (>= secs year*) (pr (trunc:/ secs year*) "y")
          (>= secs day*)  (pr (trunc:/ secs day*)  "d")
          (>= secs hour*) (pr (trunc:/ secs hour*) "h")
                          (pr (max 1 (trunc:/ secs min*)) "m")))))


; Voting

; A user needs legit-threshold karma for a vote to count if there has 
; already been a vote from the same IP address.  A new account below both
; new- thresholds won't affect rankings, though such votes still affect 
; scores unless not a legit-user.

(= legit-threshold* 0 new-age-threshold* 0 new-karma-threshold* 2)

(def legit-user ((t user me))
  (or (editor user)
      (> (karma user) legit-threshold*)))

(def possible-sockpuppet ((t user me))
  (or (ignored user)
      (< (uvar user weight) .5)
      (and (< (user-age user) new-age-threshold*)
           (< (karma user) new-karma-threshold*))))

(= downvote-ratio-limit* .65 votewindow* 100)

(or= recent-votes* nil)

(def votable (i)
  (and (~voted i) (live|author i)))

; Note: if vote-for by one user changes (s 'score) while s is being
; edited by another, the save after the edit will overwrite the change.
; Actual votes can't be lost because that field is not editable.  Not a
; big enough problem to drag in locking.

(def vote-for (i (o dir 'up))
  (w/lock (vote-lock)
    (when (votable i)
      (withs (ip   (logins* (me))
              vote (list (seconds) ip (user-id) dir i!score nil)
              effect (fn (name n) (push (list name n) vote!5) n))
        (unless (or (and (or (ignored) user-key!novote)
                         (~author i))
                    (and (is dir 'down)
                         (~editor)
                         (or user-key!nodowns
                             (> (downvote-ratio) downvote-ratio-limit*)
                             ; prevention of karma-bombing
                             (just-downvoted (by i))))
                    (and (~legit-user)
                         (~author i)
                         (find [is _!1 ip] i!votes))
                    (and (isnt i!type 'pollopt)
                         (biased-voter i vote)))
          (++ i!score (effect 'score (case dir up 1 down -1)))
          (when (and (is dir 'up) (is i!type 'story))
            (= i!upvotes (+ (or i!upvotes 0) (effect 'upvotes 1))))
          ; canvote protects against sockpuppet downvote of comments
          (when (and (is dir 'up) (possible-sockpuppet))
            (++ i!sockvotes (effect 'sockvotes 1)))
          (metastory&adjust-rank i)
          (unless (or (author i)
                      (and (is ip i!ip) (~editor))
                      (is i!type 'pollopt))
            (++ (karma (by i)) (effect 'karma (case dir up 1 down -1)))
            (save-prof (by i)))
          (uncache-comment i!id))
        (if (admin) (pushnew 'nokill i!keys))
        (push vote i!votes)
        (save-item i)
        (let pvote (list (seconds) i!id (user-id) (sitename i!url) dir)
          (push pvote my!votes))
        (= (voted i) vote)
        (save-votes)
        (zap [firstn votewindow* _] my!votes)
        (save-prof)
        (push (cons i!id vote) recent-votes*)))))

; Inverse of vote-for: undo the current user's vote on i.
; hn.js sends how=un.

(def unvote-for (i)
  (w/lock (vote-lock)
    (whenlet vote (voted i)
      (each (name n) (errsafe vote!5) ; legacy votes don't have effects
        (case name
          score     (-- i!score n)
          upvotes   (= i!upvotes (max 0 (- (or i!upvotes 0) n)))
          sockvotes (-- i!sockvotes n)
          karma     (do (-- (karma (by i)) n)
                        (save-prof (by i)))
          (err "Unknown vote-for effect" name)))
      (metastory&adjust-rank i)
      (pull [is _!2 (user-id)] i!votes)
      (save-item i)
      (wipe (voted i))
      (save-votes)
      (pull [is _!1 i!id] my!votes)
      (save-prof)
      (uncache-comment i!id))))

; redefined later

(def biased-voter (i vote) nil)

; ugly to access vote fields by position number

(def downvote-ratio ((o sample 20))
  (ratio [is _!1!3 'down]
         (keep [let u (by (item _!0))
                 (no (me|ignored u))]
               (bestn sample (compare > car:cadr) (tablist (votes))))))

(def just-downvoted (victim (o n 3))
  (let prev (firstn n (recent-votes-by))
    (and (is (len prev) n)
         (all (fn ((id sec ip voter dir score))
                (and (author (item id) victim) (is dir 'down)))
              prev))))

; Ugly to pluck out fourth element.  Should read votes into a vote
; template.  They're stored slightly differently in two diff places: 
; in one with the voter in the car and the other without.

(def recent-votes-by ((t user me))
  (keep [is _!3 (user-id user)] recent-votes*))


; Story Submission

(newsop submit ()
  (if user
      (submit-page)
      (submit-login-warning)))

(def submit-login-warning ((o url "") (o title "") (o text ""))
  (login-page 'both "You have to be logged in to submit."
              {do (newslog 'submit-login)
                  (submit-page url title text)}))

(def submit-parse-csv (raw (o up nil))
  (dedup
    (keep [~blank _]
          (map (fn (tok)
                 (let s (trim tok)
                   (if up (upcase s) (downcase s))))
               (tokens (or raw "") #\,)))))

(def submit-meta-from-args ()
  (obj kind     (downcase (trim (or arg!kind "macro")))
       source   (trim (or arg!source ""))
       duration (trim (or arg!duration ""))
       symbols  (trim (or arg!symbols ""))
       tags     (trim (or arg!tags ""))))

(def submit-kind-btn (cur val label sub)
  (pr "<button type=\"button\" class=\"submit-kind-pill"
      (if (is cur val) " is-active" "")
      "\" data-submit-kind=\"" val "\" aria-pressed=\"" (if (is cur val) "true" "false") "\">"
      "<span class=\"submit-kind-name\">" label "</span>"
      "<span class=\"submit-kind-sub\">" sub "</span></button>"))

(def submit-page ((o url "") (o title "") (o text "") (o msg) (o meta nil))
  (withs (m        (or meta (obj kind "macro" source "" duration "" symbols "" tags ""))
          kind     (let k (downcase (trim (or m!kind "macro")))
                     (if (in k "macro" "opinion" "technical" "company" "podcast") k "macro"))
          source   (or m!source "")
          duration (or m!duration "")
          symbols  (or m!symbols "")
          tags     (or m!tags ""))
    (minipage "Submit"
      (tag (div class "submit-shell")
        (tag (div class "submit-card")
          (tag (div class "submit-head")
            (tag (h1 class "submit-title") (pr "Submit a story"))
            (tag (p class "submit-sub")
              (pr "Choose the post type first — required metadata adapts automatically so your post lands on the right board and filters.")))
          (when msg
            (tag (div class "auth-alert") (pr msg)))
          (urform (w/lock submit-lock*
                    (process-story arg!url arg!title arg!text (submit-meta-from-args)))
            (pr "<div id=\"submit-meta-form\" data-submit-site=\"trader\">")
            (tag (div class "form-field")
              (pr "<label class=\"form-label\">Post type <span class=\"form-req\">*</span></label>")
              (pr "<input type=\"hidden\" id=\"submit-kind\" name=\"kind\" value=\"" kind "\">")
              (tag (div class "submit-kind-grid")
                (submit-kind-btn kind "macro"     "Macro"     "Policy & rates")
                (submit-kind-btn kind "opinion"   "Opinion"   "Essays & letters")
                (submit-kind-btn kind "technical" "Technical" "Quant & research")
                (submit-kind-btn kind "company"   "Company"   "Tickers & filings")
                (submit-kind-btn kind "podcast"   "Podcast"   "Audio episodes")))
            (tag (div class "form-field")
              (tag (div class "form-label-row")
                (pr "<label class=\"form-label\" for=\"submit-title\">Title <span class=\"form-req\">*</span></label>")
                (tag (span id "submit-title-count" class "form-counter")
                  (pr (len (or title "")) " / " title-limit*)))
              (pr "<input id=\"submit-title\" class=\"form-input\" type=\"text\" name=\"title\" maxlength=\""
                  title-limit*
                  "\" placeholder=\"Clear, factual headline (e.g. Fed balance sheet runoff slows to $25B/mo)\" value=\""
                  (tostring (presc (or title "")))
                  "\" required autofocus>"))
            (tag (div class "form-field")
              (pr "<label class=\"form-label\" for=\"submit-url\">URL <span id=\"submit-url-req\" class=\"form-opt\">(optional for discussion)</span></label>")
              (pr "<input id=\"submit-url\" class=\"form-input\" type=\"url\" name=\"url\" placeholder=\"https://...\" value=\""
                  (tostring (presc (or url "")))
                  "\">"))
            (tag (div class "submit-meta-grid")
              (pr "<div class=\"form-field\" data-for-types=\"macro,opinion,technical,company,podcast\">")
                (pr "<label class=\"form-label\" for=\"submit-source\"><span id=\"submit-source-label\">Source / Publication</span> <span id=\"submit-source-req\" class=\"form-opt\">(optional)</span></label>")
                (pr "<input id=\"submit-source\" class=\"form-input\" type=\"text\" name=\"source\" maxlength=\"60\" placeholder=\"e.g. The Diff, BIS, FT, Odd Lots\" value=\""
                    (tostring (presc source))
                    "\">")
              (pr "</div>")
              (pr "<div class=\"form-field\" data-for-types=\"podcast\">")
                (pr "<label class=\"form-label\" for=\"submit-duration\">Episode Duration <span class=\"form-opt\">(optional)</span></label>")
                (pr "<input id=\"submit-duration\" class=\"form-input\" type=\"text\" name=\"duration\" maxlength=\"16\" placeholder=\"e.g. 54m or 1h20m\" value=\""
                    (tostring (presc duration))
                    "\">")
              (pr "</div>")
              (pr "<div class=\"form-field\" data-for-types=\"company,macro,opinion,technical,podcast\">")
                (pr "<label class=\"form-label\" for=\"submit-symbols\">Ticker Symbol(s) <span id=\"submit-symbols-req\" class=\"form-opt\">(optional)</span></label>")
                (pr "<input id=\"submit-symbols\" class=\"form-input\" type=\"text\" name=\"symbols\" maxlength=\"60\" placeholder=\"e.g. NVDA, AAPL, ANT, SPCX\" value=\""
                    (tostring (presc symbols))
                    "\">")
              (pr "</div>"))
            (tag (div class "form-field")
              (pr "<label class=\"form-label\" for=\"submit-tags\">Topic Tags <span id=\"submit-tags-req\" class=\"form-opt\">(comma-separated, up to 4)</span></label>")
              (pr "<input id=\"submit-tags\" class=\"form-input\" type=\"text\" name=\"tags\" maxlength=\"120\" placeholder=\"e.g. fed, rates, oil-energy, quant, ai-capex\" value=\""
                  (tostring (presc tags))
                  "\">")
              (pr "<div class=\"submit-tag-suggestions\" aria-label=\"Quick topic tags\">"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"fed\">+ fed</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"rates\">+ rates</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"oil-energy\">+ oil-energy</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"tariffs-trade\">+ tariffs-trade</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"quant\">+ quant</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"valuation\">+ valuation</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"credit-banks\">+ credit-banks</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"ai-capex\">+ ai-capex</button>"
                  "<button type=\"button\" class=\"submit-tag-chip\" data-add-tag=\"geopolitics\">+ geopolitics</button>"
                  "</div>"))
            (tag (div class "form-field")
              (pr "<label class=\"form-label\" for=\"submit-text\">Notes or discussion prompt <span class=\"form-opt\">(optional)</span></label>")
              (pr "<textarea id=\"submit-text\" class=\"form-textarea\" name=\"text\" rows=\"4\" placeholder=\"Add key takeaways, context, or a question for the community…\">")
              (only&presc text)
              (pr "</textarea>"))
            (tag (div class "form-actions")
              (pr "<button class=\"btn-primary\" type=\"submit\">Submit story</button>")
              (tag (a class "btn-ghost" href "/") (pr "Cancel")))
            (tag (p class "form-hint")
              (pr "By submitting, you confirm you have the right to share this content and agree to the ")
              (tag (a href "https://allthenews.fyi/terms") (pr "Terms of Use"))
              (pr ". Odd Solutions Ltd accepts no liability for user submissions or linked sites."))
            (pr "</div>"))
          (tag (div class "submit-guide")
            (pr submit-instructions*)))))))

(= submit-instructions*
   "Leave url blank to submit a question for discussion. If there is
   no url, text will appear at the top of the thread. If there is a
   url, text is optional.")

; For use by outside code like bookmarklet.
; http://news.domain.com/submitlink?u=http://foo.com&t=Foo
; Added a confirm step to avoid xss hacks.

(newsop submitlink (url title text)
  (if user
      (submit-page url title text)
      (submit-login-warning url title text)))

(= title-limit* 80
   retry*       "Please try again."
   toolong*     "Please make title < @title-limit* characters."
   toofast*     "You're submitting too fast.  Please slow down.  Thanks."
   spammage*    "Stop spamming us.  You're wasting your time.")

; Only for annoyingly high-volume spammers. For ordinary spammers it's
; enough to ban their sites and ip addresses.

(disktable big-spamsites* (+ newsdir* "big-spamsites"))

(def validate-submit-meta (url meta)
  (when meta
    (withs (kind (let k (downcase (trim (or meta!kind "macro")))
                   (if (in k "macro" "opinion" "technical" "company" "podcast") k "macro"))
            src  (trim (or meta!source ""))
            syms (submit-parse-csv meta!symbols t)
            tags (submit-parse-csv meta!tags nil))
      (if (and (is kind "company") (blank url))
           "Company posts require an article or filing URL."
          (and (is kind "company") (no syms))
           "Company posts require at least one ticker symbol (e.g. NVDA, AAPL, ANT)."
          (and (is kind "podcast") (blank url))
           "Podcast submissions require an episode URL."
          (and (is kind "podcast") (blank src))
           "Podcast submissions require the podcast show name (e.g. Odd Lots, Acquired)."
          (and (is kind "opinion") (~blank url) (blank src))
           "Opinion links require the author or publication name (e.g. The Diff, Net Interest)."
          (and (is kind "technical") (no tags))
           "Technical & quant posts require at least one topic tag (e.g. quant, valuation, options)."
          nil))))

(def process-story (url title text (o meta nil))
  (aif (and (~blank url) (live-story-w/url url))
       (do (vote-for it)
           (item-url it!id))
       (if (no (me))
            (flink {submit-login-warning url title text})
           (no (and (blank|valid-url url)
                    (~blank title)))
            (flink {submit-page url title text retry* meta})
           (unless (admin) (len> title title-limit*))
            (flink {submit-page url title text toolong* meta})
           (validate-submit-meta url meta)
            (flink {submit-page url title text it meta})
           ; could also match (recent-spam:sitename url)
           (big-spamsites*:sitename url)
            (flink {msgpage spammage*})
           (oversubmitting 'story url)
            (flink {msgpage toofast*})
           (withs (septext (and (~blank url) (~blank text))
                   s (create-story url (process-title title)
                                   (unless septext text))
                   c (if septext (create-comment s text)))
             (when meta
               (withs (kind (let k (downcase (trim (or meta!kind "macro")))
                              (if (in k "macro" "opinion" "technical" "company" "podcast") k "macro"))
                       src  (trim (or meta!source ""))
                       dur  (trim (or meta!duration ""))
                       full-src (if (and (is kind "podcast") (~blank src) (~blank dur))
                                    (string src " (" dur ")")
                                    src)
                       syms (submit-parse-csv meta!symbols t)
                       extra-tags (firstn 4 (submit-parse-csv meta!tags nil))
                       all-tags (dedup (cons kind extra-tags)))
                 (backlog-register-submitted-story s full-src syms all-tags)))
             (story-ban-test s url)
             (when (ignored (me)) (kill s 'ignored))
             (submit-item s)
             (when c (submit-item c))
             (maybe-ban-ip s)
             (gen-topstories)
             "/"))))

(def submit-item (i)
  (referral-apply-bonus i (me))
  (push i!id my!submitted)
  (save-prof)
  (vote-for i))

(def recent-spam (site)
  (and (caris (banned-sites* site) 'ignore)
       (recent-items [is (sitename _!url) site] (* 12 hour*))))

(def recent-items (test secs)
  (let cutoff (- (seconds) secs)
    (latest-items test [< _!time cutoff])))

; Turn this on when spam becomes a problem.

(= enforce-oversubmit* nil)

; New user can't submit more than 2 stories in a 3 hour period.
; Give overeager users the key toofast to make limit permanent.

(def oversubmitting (kind (o url))
  (and enforce-oversubmit*
       (or user-key!toofast
           (ignored)
           (< (user-age) new-age-threshold*)
           (< (karma) new-karma-threshold*))
       (len> (recent-items [or (author _) (is _!ip (ip))] (* 3 hour*))
             (if (is kind 'story)
                 (if (bad-user) 0 1)
                 (if (bad-user) 1 10)))))

; Note that by deliberate tricks, someone could submit a story with a 
; blank title.

(diskvar scrubrules* (+ newsdir* "scrubrules"))

(def process-title (s)
  (lets s2 (multisubst scrubrules* s)
    (zap upcase (s2 0))))

(def live-story-w/url (url) 
  (aand (url->story* (canonical-url url)) (check (item it) live)))

(load "sitename.arc")

(def create-story (url title text)
  (newslog 'create url (list title))
  (lets s (inst 'item 'type 'story 'id (new-item-id)
                      'url url 'title title
                      'text (only&md-from-form text t)
                      'by (user-id) 'ip (ip))
    (= (items* s!id) s)
    (save-item s)
    (register-story s)
    (add-item s stories*)))

(def register-story (s (o url s!url) (o site (sitename url)))
  (unless (blank url)
    (register-url s url)
    (process-url s url site)
    (save-site-items)))

(def register-comment (c text)
  (awhen (urls text)
    (each url it (process-url c url))
    (save-site-items)))

(def process-url (i (o url i!url) (o site (sitename url)))
  (when site
    (put-site-item i site)
    ; for e.g. "github.com/antirez", also register "github.com"
    (aif (root-site site) (put-site-item i it))))

(def root-site (site) (aif (pos #\/ site) (cut site 0 it)))

(disktable sitename->items* (+ newsdir* "sitename-items"))

(def save-site-items () (todisk sitename->items*))

(def put-site-item (i (o site (sitename i!url)))
  (if site (insortnew > i!id (sitename->items* site))))


; Bans

; user is the user being ignored. actor is who's doing the
; ignoring; defaults to (the me) for interactive ignores, but
; site-ban-test / comment-ban-test pass nil to record a system
; action with no human actor.
(def ignore (user cause (t actor me))
  (set (ignored user))
  (save-prof user)
  (log-ignore user cause actor))

(diskvar ignore-log* (+ newsdir* "ignore-log"))

(def log-ignore (user cause (t actor me))
  (w/lock ignore-log-lock*
    (todisk ignore-log* (cons (list user actor cause) ignore-log*))))

; Kill means stuff with this substring gets killed. Ignore is stronger,
; means that user will be auto-ignored.  Eventually this info should
; be stored on disk and not in the source code.

(disktable banned-ips*     (+ newsdir* "banned-ips"))   ; was ips
(disktable banned-sites*   (+ newsdir* "banned-sites")) ; was sites

(diskvar  comment-kill*    (+ newsdir* "comment-kill"))
(diskvar  comment-ignore*  (+ newsdir* "comment-ignore"))

(= ip-ban-threshold* 3)

(def set-ip-ban (ip yesno (o info) (t actor me))
  (= (banned-ips* ip) (and yesno (list actor (seconds) info)))
  (todisk banned-ips*))

(def set-site-ban (site ban (o info) (t actor me))
  (= (banned-sites* site) (and ban (list ban actor (seconds) info)))
  (todisk banned-sites*))

; Kill submissions from banned ips, but don't auto-ignore users from
; them, because eventually ips will become legit again.

; Note that ban tests are only applied when a link or comment is
; submitted, not each time it's edited.  This will do for now.

(def story-ban-test (i url)
  (site-ban-test i url)
  (ip-ban-test i)
  (hook 'story-ban-test i url))

(def site-ban-test (i url)
  (whenlet ban (banned-sites* (sitename url))
    (if (caris ban 'ignore) (ignore (me) 'site-ban nil))
    (kill i 'site-ban)))

(def ip-ban-test (i)
  (if (banned-ips* (ip)) (kill i 'banned-ip)))

(def comment-ban-test (i string kill-list ignore-list (t user me))
  (when (some [posmatch _ string] ignore-list)
    (ignore user 'comment-ban nil))
  (when (or (banned-ips* (ip)) (some [posmatch _ string] kill-list))
    (kill i 'comment-ban)))

; An IP is banned when multiple ignored users have submitted over
; ban-threshold* (currently loaded) dead stories from it.  

; Can consider comments too if that later starts to be a problem,
; but the threshold may start to be higher because then you'd be
; dealing with trolls rather than spammers.

(def should-ban-ip (s)
  (when (and (dead s) (ignored (by s)))
    (let bads (loaded-items (andf dead&astory [same-ip _ s]))
      (and (len> bads ip-ban-threshold*)
           (some [and (ignored:by _) (~same-author _ s)] bads)))))

(def maybe-ban-ip (s)
  (if (should-ban-ip s) (set-ip-ban s!ip t nil nil)))

(def killallby (user) 
  (map [kill _ 'all] (submissions user)))

; Only called from repl.

(def kill-whole-thread (c)
  (kill c 'thread)
  (map0 kill-whole-thread (kids c)))


; Polls

; a way to add a karma threshold for voting in a poll
;  or better still an arbitrary test fn, or at least pair of name/threshold.
; option to sort the elements of a poll when displaying
; exclusive field? (means only allow one vote per poll)

(= poll-threshold* 1)

(newsop newpoll ()
  (if (and user (>= (karma user) poll-threshold*))
      (newpoll-page)
      (pr "Sorry, you need @poll-threshold* karma to create a poll.")))

(def newpoll-page ((o title "Poll: ") (o text "") (o opts "") (o msg))
  (minipage "New Poll"
    (pagemessage msg)
    (urform (w/lock submit-lock*
              (process-poll arg!title
                            (md-from-form arg!text t)
                            arg!choices))
      (tab
        (row "title"   (input "title" title 50))
        (row "text"    (textarea "text" 4 50 (only&pr text)))
        (row ""        "Use blank lines to separate choices:")
        (row "choices" (textarea "choices" 7 50 (only&pr opts)))
        (row ""        (submit))))))

(= fewopts* "A poll must have at least two options.")

(def process-poll (title text opts)
  (if (or (blank title) (blank opts))
       (flink {newpoll-page title text opts retry*})
      (len> title title-limit*)
       (flink {newpoll-page title text opts toolong*})
      (len< (paras opts) 2)
       (flink {newpoll-page title text opts fewopts*})
      (let p (create-poll (multisubst scrubrules* title) text opts)
        (ip-ban-test p)
        (when (ignored) (kill p 'ignored))
        (submit-item p)
        (maybe-ban-ip p)
        "newest")))

(def create-poll (title text opts)
  (newslog 'create-poll title)
  (lets p (inst 'item 'type 'poll 'id (new-item-id)
                      'title title 'text text
                      'by (user-id) 'ip (ip))
    (= p!parts (map !id (map [create-pollopt p nil nil _]
                             (paras opts))))
    (= (items* p!id) p)
    (save-item p)
    (add-item p stories*)))

(def create-pollopt (p url title text)
  (lets o (inst 'item 'type 'pollopt 'id (new-item-id)
                      'url url 'title title 'text text 'parent p!id
                      'by (user-id) 'ip (ip))
    (= (items* o!id) o)
    (save-item o)
    (vote-for o)))

(def add-pollopt-page (p)
  (minipage "Add Poll Choice"
    (urform (do (add-pollopt p arg!x)
                (item-url p!id))
      (tab
        (row "text" (textarea "x" 4 50))
        (row ""     (submit))))))

(def add-pollopt (p text)
  (unless (blank text)
    (let o (create-pollopt p nil nil text)
      (++ p!parts (list o!id))
      (save-item p))))

(def display-pollopts (p whence)
  (each o (visible (map item p!parts))
    (display-pollopt nil o whence)
    (spacerow 7)))

(def display-pollopt (n o whence)
  (tag (tr class 'athing id o!id)
    (display-item-number n)
    (tag (td valign 'top class 'votelinks)
      (votelinks o whence))
    (tag (td class 'comment)
      (tag (div style "margin-top:1px;margin-bottom:0px")
        (if (~cansee o) (pr (pseudo-text o))
            (~live o)        (spanclass cdd
                               (presc (if (~blank o!title) o!title o!text)))
                             (if (and (~blank o!title) (~blank o!url))
                                 (link o!title o!url)
                                 (fontcolor black (presc o!text)))))))
  (tr (tag (td colspan 2))
      (tag (td class 'default)
        (spanclass comhead
          (itemscore o)
          (unvotelink o whence)
          (editlink o)
          (let whenceid (string whence "#" o!id)
            (killlink o whenceid)
            (deletelink o whenceid))
          (deadmark o)))))


; Individual Item Page (= Comments Page of Stories)

(def viewing-item (id)
  (and (op "item") (is (string id) arg!id)))

(def item-or-hn-url (id (o anchor))
  ; Imported discussions are available locally, so timestamps and comment
  ; links should not unexpectedly send readers back to Hacker News.
  (item-url id anchor))

(defmemo item-url (id (o anchor))
  (string (if id "item?id=") id (if anchor "#") anchor))

(newsop item (id)
  (unless (safe-item id)
    (awhen (safe-posint id)
      (tostring:errsafe:import-story it)))
  (let s (safe-item id)
    (if (news-type s)
        (do (if (deleted s) (note-baditem))
            (item-page s))
        (do (note-baditem)
            (pr "No such item.")))))

(def import-story (id)
  (let story (hn-superparent id)
    (when (is story!type "story")
      (scrape-and-import! story!id))))

(def hn-item (id)
  (aand (safe-posint id)
        (errsafe:from-json:http-fetch
          (+ "https://hacker-news.firebaseio.com/v0"
             "/item/" id ".json"))))

(def hn-superparent (id)
  (aand (hn-item id) (if it!parent (hn-superparent it!parent) it)))

(newsopr item.json (id)
  (responding type-header*!json (prn)
    (prjson:item-api id)))

(def item-api (id)
  (w/me nil
    (whenlet i (safe-item id)
      (let del (deleted i)
        (when (news-type i)
          (obj by          (unless del (by i))
               dead        (unless del (~live i))
               deleted     del
               descendants (unless del
                             (if (in i!type 'story 'poll)
                               (- (visible-family i) 1)))
               id          i!id
               kids        (unless del (map !id (keep cansee (ranked-kids i))))
               parent      (if (~in i!type 'pollopt) i!parent)
               parts       (unless del (keep cansee:item i!parts))
               poll        (if (in i!type 'pollopt) i!parent)
               score       (unless del (if (cansee-score i) (scoreof i)))
               source      (unless del i!source)
               symbols     (unless del (or i!symbols 'empty))
               tags        (unless del (or i!tags 'empty))
               text        (unless del (check i!text ~empty))
               time        i!time
               title       (unless del (check i!title ~empty))
               type        i!type
               url         (unless del (check i!url ~empty))))))))

(or= baditemreqs* (table))

(= baditem-threshold* 1/100)

; Something looking at a lot of deleted items is probably the bad sort
; of crawler.  Throttle it for this server invocation.

(def note-baditem ()
  (unless (admin)
    (++ (baditemreqs* (ip) 0))
    (with (r (requests/ip* (ip)) b (baditemreqs* (ip)))
       (when (and (> r 500) (> (/ b r) baditem-threshold*))
         (set (throttle-ips* (ip)))))))

; redefined later

(def news-type (i) (and i (in i!type 'story 'comment 'poll 'pollopt)))

(def ranked-siblings (items)
  (sort (compare > (memo frontpage-rank)) items))

(def ranked-kids (i)
  (ranked-siblings:kids i))

(def item-all-tags (s)
  (or s!tags (and s!url (bound 'backlog-url-tags) (backlog-url-tags s!url)) nil))

(def item-overlap-count (xs ys)
  (if (or (no xs) (no ys))
      0
      (let n 0
        (each x xs
          (when (mem x ys) (++ n)))
        n)))

(def item-related-score (cand t-topics t-tags t-site)
  (with (c-topics (story-topic-tags cand)
         c-tags   (item-all-tags cand)
         c-site   (and cand!url (sitename cand!url))
         age-m    (if cand!time (minutes-since cand!time) 999999))
    (+ (* 12 (item-overlap-count t-topics c-topics))
       (* 5 (item-overlap-count t-tags c-tags))
       (if (and t-site c-site (is (downcase t-site) (downcase c-site))) 4 0)
       (if (< age-m 4320) 7
           (< age-m 20160) 5
           (< age-m 43200) 2
           (> age-m 129600) -5
           0))))

(def item-related-stories (s (o limit 5))
  (with (t-topics (story-topic-tags s)
         t-tags   (item-all-tags s)
         t-site   (and s!url (sitename s!url))
         scored   nil)
    (each cand (firstn 500 stories*)
      (when (and cand
                 (~is cand!id s!id)
                 (live cand)
                 (cansee cand)
                 (metastory cand)
                 (~blank cand!title))
        (push (cons (cons (item-related-score cand t-topics t-tags t-site)
                          (or cand!time 0))
                    cand)
              scored)))
    (map cdr
         (firstn limit
                 (sort (fn (a b)
                         (if (~is (caar a) (caar b))
                             (> (car (car a)) (car (car b)))
                             (> (cdr (car a)) (cdr (car b)))))
                       scored)))))

(def item-more-from-site (s exclude-ids (o limit 3))
  (let site (and s!url (sitename s!url))
    (when (and site (~blank site))
      (let acc nil
        (each id (sitename->items* site)
          (when (and (< (len acc) limit)
                     (~is id s!id)
                     (~mem id exclude-ids))
            (whenlet x (item id)
              (when (and (metastory x) (live x) (cansee x) (~blank x!title))
                (push x acc)))))
        (rev acc)))))

(def lucide-layers-svg ()
  (pr "<svg class=\"item-disc-ico\" width=\"15\" height=\"15\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\"/><path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\"/><path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\"/></svg>"))

(def lucide-arrow-up-right-svg ()
  (pr "<svg class=\"item-disc-ext\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M7 7h10v10\"/><path d=\"M7 17 17 7\"/></svg>"))

(def lucide-arrow-left-svg ()
  (pr "<svg class=\"item-disc-back\" width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"m12 19-7-7 7-7\"/><path d=\"M19 12H5\"/></svg>"))

(def display-item-discovery (s here)
  (with (related (item-related-stories s 5)
         site    (and s!url (sitename s!url)))
    (let more (item-more-from-site s (map !id related) 3)
      (when (or related more site)
        (do
          (pr "<section class=\"item-related-ssr\" aria-label=\"Related stories\">")
          (when related
            (tag (div class "item-disc-block")
              (tag (div class "item-disc-head")
                (pr "<h2 class=\"item-disc-title\">")
                (lucide-layers-svg)
                (pr "<span>Related stories</span></h2>")
                (tag (div class "item-disc-links")
                  (pr "<a href=\"/today\">Today</a><span class=\"item-disc-sep\">·</span><a href=\"/this-week\">This week</a><span class=\"item-disc-sep\">·</span><a href=\"/sources\">Sources</a>")))
              (tag (table border 0 cellpadding 0 cellspacing 0 class "itemlist item-disc-list")
                (each x related
                  (display-story 1 x here)))))
          (when (and site (~blank site) more)
            (tag (div class "item-disc-block item-disc-source-block")
              (tag (div class "item-disc-head")
                (pr "<h2 class=\"item-disc-title\">")
                (story-favicon-html s!url)
                (pr "<span>More from ")
                (presc site)
                (pr "</span></h2>")
                (pr "<a class=\"item-disc-source-link\" href=\"/source/" (urlencode site) "\"><span>All from ")
                (presc site)
                (pr "</span>")
                (lucide-arrow-up-right-svg)
                (pr "</a>"))
              (tag (table border 0 cellpadding 0 cellspacing 0 class "itemlist item-disc-list")
                (each x more
                  (display-story 1 x here)))))
          (tag (div class "item-disc-footer")
            (pr "<a class=\"item-disc-pill\" href=\"/\">")
            (lucide-arrow-left-svg)
            (pr "<span>All stories</span></a>")
            (when (and site (~blank site) (no more))
              (pr "<a class=\"item-disc-pill\" href=\"/source/" (urlencode site) "\"><span>All from ")
              (presc site)
              (pr "</span>")
              (lucide-arrow-up-right-svg)
              (pr "</a>"))
            (pr "<a class=\"item-disc-pill\" href=\"/this-week\"><span>This week</span>")
            (lucide-arrow-up-right-svg)
            (pr "</a>")
            (pr "<a class=\"item-disc-pill\" href=\"/sources\"><span>All sources</span>")
            (lucide-arrow-up-right-svg)
            (pr "</a>"))
          (pr "</section>"))))))

(def item-page (i)
  (w/the-if story (if (metastory i) i)
    (with (title (and (cansee i)
                      (or i!title (aand i!text (ellipsize (striptags it)))))
           here (item-url i!id))
      (longpage (pagems) nil nil title here
        (tag (table class 'fatitem border 0)
          (display-item nil i here)
          (display-item-text i)
          (when (apoll i)
            (spacerow 10)
            (tr (tag (td colspan 3)
                  (tab (display-pollopts i here)))))
          (when (cansee&comments-active i)
            (spacerow 6)
            (tr (tag (td colspan 3 class "item-comment-cell")
                  (comment-form i here)))))
        (when (and i!kids (commentable i))
          (br)
          (w/the comment-nav (comment-navs:ranked-kids i)
            (tag (table border 0 class 'comment-tree)
              (display-subcomments i here))))
        (when (and (metastory i) (cansee i))
          (display-item-discovery i here))))))

(def commentable (i) (in i!type 'story 'comment 'poll))

; By default the ability to comment on an item is turned off after 
; 14 days, but this can be overriden with commentable key.

(= commentable-threshold* (* 14 day*))

(def comments-active (i)
  ;(or (admin)
      (and (~announcement i)
           (live&commentable i)
           (live:superparent i)
           (or (< (item-age i) (/ commentable-threshold* min*))
               (mem 'commentable i!keys))))


(or= displayfn* (table))

(= (displayfn* 'story)   (fn (n i here inlist)
                           (display-story n i here)))

(= (displayfn* 'comment) (fn (n i here inlist)
                           (display-comment n i here nil 0 t (no inlist))))

(= (displayfn* 'poll)    (displayfn* 'story))

(= (displayfn* 'pollopt) (fn (n i here inlist)
                           (display-pollopt n i here)))

(def display-item (n i here (o inlist))
  ((displayfn* (i 'type)) n i here inlist))

(def superparent (i)
  (aif i!parent (superparent:item it) i))

(def display-item-text (s)
  (when (and (metastory&cansee s) (~blank s!text))
    (tr (tag (td colspan 3 class "item-toptext-cell")
          (tag (div class "toptext")
            (pr s!text))))))


; Edit Item

(def edit-url (i) (+ "edit?id=" i!id))

(newsop edit (id)
  (let i (safe-item id)
    (if (and (only&cansee&editable-type i)
             (or (admin) (news-type|author i)))
        (edit-page i)
        (pr "No such item."))))

(def editable-type (i) (fieldfn* i!type))

(or= fieldfn* (table))

(= (fieldfn* 'story)
   (fn (s)
     (with (a (admin)  e (editor)  x (canedit s)
            md (if (nolinks s) 'mdtext2 'mdtext))
       `((string1 title     ,s!title        t ,x)
         (url     url       ,s!url          t ,e)
         (,md     text      ,s!text         t ,x)
         ,@(standard-item-fields s a e x)))))

(= (fieldfn* 'comment)
   (fn (c)
     (with (a (admin)  e (editor)  x (canedit c))
       `((mdtext  text      ,c!text         t ,x)
         ,@(standard-item-fields c a e x)))))

(= (fieldfn* 'poll)
   (fn (p)
     (with (a (admin)  e (editor)  x (canedit p))
       `((string1 title     ,p!title        t ,x)
         (mdtext2 text      ,p!text         t ,x)
         ,@(standard-item-fields p a e x)))))

(= (fieldfn* 'pollopt)
   (fn (p)
     (with (a (admin)  e (editor)  x (canedit p))
       `((string  title     ,p!title        t ,x)
         (url     url       ,p!url          t ,x)
         (mdtext2 text      ,p!text         t ,x)
         ,@(standard-item-fields p a e x)))))

(def standard-item-fields (i a e x)
       `((int     votes     ,(len i!votes) ,a  nil)
         (int     score     ,i!score        t ,a)
         (int     sockvotes ,i!sockvotes   ,a ,a)
         (yesno   dead      ,(dead i)      ,e ,e)
         (yesno   deleted   ,(deleted i)   ,a ,a)
         (sexpr   flags     ,i!flags       ,a nil)
         (sexpr   keys      ,i!keys        ,a ,a)
         (string  ip        ,i!ip          ,e  nil)))

; Should check valid-url etc here too.  In fact make a fn that
; does everything that has to happen after submitting a story,
; and call it both there and here.

(def edit-page (i)
  (let here (edit-url i)
    (shortpage nil nil "Edit" here
      (tab (display-item nil i here)
           (display-item-text i))
      (br2)
      (vars-form ((fieldfn* i!type) i)
                 (fn (name val)
                   (unless (ignore-edit i name val)
                     (when (and (is name 'dead) val (~dead i))
                       (log-kill i))
                     (= (i name) val)
                     (when (and (is name 'text) (acomment i))
                       (register-comment i (unmarkdown val)))
                     (when (and (is name 'url) (metastory i))
                       (register-story i))))
                 {do (if (admin) (pushnew 'locked i!keys))
                     (save-item i)
                     (metastory&adjust-rank i)
                     (uncache-comment i!id)
                     here})
      (hook 'edit i))))

(def ignore-edit (i name val)
  (case name title (unless (admin) (len> val title-limit*))
             dead  (and (mem 'nokill i!keys) (~admin))))

 
; Comment Submission

(def comment-login-warning (parent whence (o text))
  (login-page 'both "You have to be logged in to comment."
              {do (newslog 'comment-login)
                  (addcomment-page parent whence text)}))

(def addcomment-page (parent whence (o text) (o msg))
  (minipage "Add Comment"
    (pagemessage msg)
    (tab
      (let here (flink {addcomment-page parent whence text msg})
        (display-item nil parent here))
      (spacerow 10)
      (row "" (comment-form parent whence text)))))

(= noob-comment-msg*
   "Please keep comments thoughtful, civil, and useful to other Trader News readers.")

; Comment forms last for 30 min (- cache time)

(def comment-form (parent whence (o text) (t user me))
  (tarform (* 1/2 hour*)
           (when-umatch/r user
             (w/lock submit-lock*
               (process-comment parent arg!text whence)))
    (tag (div class "item-comment-box")
      (pr "<textarea name=\"text\" rows=\"4\" cols=\"80\" wrap=\"virtual\" placeholder=\""
          (if (acomment parent) "Write a reply..." "Add to the discussion...")
          "\">")
      (aif text (presc (unmarkdown it)))
      (pr "</textarea>")
      (when (and noob-comment-msg* (noob user))
        (tag (div class "item-comment-note") (pr noob-comment-msg*)))
      (tag (div class "item-comment-actions")
        (submit (if (acomment parent) "Reply" "Add comment"))
        (formatdoc-link)))))

(= comment-threshold* -20)

; Have to remove #\returns because a form gives you back "a\r\nb"
; instead of just "a\nb".   Maybe should just remove returns from
; the vals coming in from any form, e.g. in aform.

(def process-comment (parent text whence)
  (aif (~me)
        (flink {comment-login-warning parent whence text})
       (empty text)
        (flink {addcomment-page parent whence text retry*})
       (oversubmitting 'comment)
        (flink {msgpage toofast*})
       (find-duplicate-comment parent (normalize-text text))
        (string whence "#" it!id)
        (let c (create-comment parent text)
          (comment-ban-test c text comment-kill* comment-ignore*)
          (if (bad-user) (kill c 'ignored/karma))
          (submit-item c)
          (string whence "#" c!parent))))

(def normalize-text (text)
  (unmarkdown (md-from-form text)))

(def find-duplicate-comment (parent text)
  (catch
    (each k parent!kids
      (whenlet i (item k)
        (when (and (author&cansee i)
                   (is (unmarkdown i!text) text))
          (throw i))))))

(def bad-user ((t u me))
  (or (ignored u) (< (karma u) comment-threshold*)))

(def create-comment (parent text)
  (newslog 'comment parent!id)
  (lets c (inst 'item 'type 'comment 'id (new-item-id)
                      'text (md-from-form text) 'parent parent!id
                      'by (user-id) 'ip (ip))
    (= (items* c!id) c)
    (save-item c)
    (push c!id parent!kids)
    (save-item parent)
    (add-item c comments*)
    (register-comment c text)))

; Comment Display

; A comment is collapsed if an admin marks it as collapsed with the
; "collapse" link or the user collapsed it with the [-] button.

(def collapsed (c)
  (or (mem 'collapsed c!keys)
      (and (me) (mem c!id my!collapsed))))

; hn.js sends this on every [-]/[+] toggle (when logged in) so the choice
; persists across page loads.  Fire-and-forget: the response is ignored.

(newsop collapse (id un)
  (when (me)
    (whenlet c (safe-item id)
      (= (mem c!id my!collapsed) (no un))
      (save-prof))))

(def display-comments (cs whence (o indent 0) (o initialpar t) (o initialon t))
  (w/the comment-nav (comment-navs cs)
    (each c cs
      (display-comment-tree c whence indent initialpar initialon))))

; collhidden is true when an ancestor is collapsed, so this comment starts
; out hidden (noshow); its own collapsed state hides its body and descendants.

(def display-comment-tree (c whence (o indent 0) (o initialpar) (o initialon)
                                     (o collhidden))
  (when (cansee-descendant c)
    (display-1comment c whence indent initialpar initialon collhidden)
    (display-subcomments c whence (+ indent 1) (or collhidden (collapsed c)))))

(def display-1comment (c whence indent showpar showon (o collhidden))
  (tag (tr class (+ "athing comtr" (if (collapsed c) " coll" "")
                                   (if collhidden " noshow" ""))
           id c!id)
    (td (tab (display-comment nil c whence t indent showpar showon)))))

(def display-subcomments (c whence (o indent 0) (o collhidden))
  (each k (ranked-kids c)
    (display-comment-tree k whence indent (> indent 0) nil collhidden)))

(def display-comment (n c whence (o astree) (o indent 0)
                                 (o showpar) (o showon))
  (tr (when astree (tag (td class 'ind indent indent) (hspace (* indent 40))))
      (tag (td valign 'top class (+ "votelinks" (if (and astree (collapsed c))
                                                     " nosee" "")))
        (votelinks c whence t))
      (display-comment-body c whence astree indent showpar showon)))

; Comment caching doesn't make generation of comments significantly
; faster, but may speed up everything else by generating less garbage.

; It might solve the same problem more generally to make html code
; more efficient.

(or= comment-cache* (table) comment-gen* (table))

(or= comments-printed* 0 cc-hits* 0)

(= comment-caching* t) 

; Bumping the generation is enough to invalidate: it is part of the
; cache key, so the stale body simply loses the next key comparison and
; gets overwritten in place.

(def uncache-comment (id)
  (++ (comment-gen* id 0)))

; Cache the body of a comment as rendered for a logged-out viewer.
;
; comment-cache* holds ONE slot per comment id, and the slot is a
; (key body) pair.  A lookup recomputes the key and compares it to the
; stored one; a miss overwrites the slot.  So the cache is self-pruning
; -- it can never hold more entries than there are comments, whatever
; changes about how a comment renders -- and nothing has to know in
; advance which inputs might invalidate an entry, only how to hash them
; into the key.
;
; What goes in the key is everything gen-comment-body reads besides the
; item itself: where it is being rendered (whence, indent, showpar,
; showon), its position in the thread (the comment-nav entry, so that
; reordering a thread can't leave a comment pointing prev/next/root at
; stale neighbours), the generation counter that uncache-comment bumps,
; and the age bucket, since the body prints a relative "N hours ago".

(def comment-cache-key (c whence indent showpar showon)
  (list whence indent showpar showon
        (cnav c 'root) (cnav c 'prev) (cnav c 'next) (cnav c 'n)
        (comment-gen* c!id 0)
        (cc-timeout c!time)))

(def display-comment-body (c whence astree indent showpar showon)
  (++ comments-printed*)
  (if (should-cache-comment c astree)
      (writebytes (cached-comment-bytes c whence indent showpar showon))
      (gen-comment-body c whence astree indent showpar showon)))

; Only for logged-out viewers.  A logged-in one gets flag/fave/unvote
; links baked into the body, and an admin gets kill/blast/delete as
; well, so those bodies are viewer-specific and not sharable.  (Keying
; on the viewer instead would work, but with one slot per comment two
; people reading at once would just evict each other.)

; astree is required for two reasons.  recache-comment always generates
; the body with astree t -- a tree render carries root/prev/next links
; and an anchored whenceid, where a flat listing carries context and
; flag links instead -- so a listing handed a cached body would show the
; wrong navigation.  And it keeps the cache off the tostring paths: the
; pages newscache buffers into a string, and the story-refill endpoint,
; all render comments with astree nil, so writebytes only ever sees the
; socket's fd-stream.  Nothing depends on that second one for
; correctness -- writebytes decodes rather than signalling when it is
; handed a string stream -- but it is the difference between giving the
; socket bytes it can use verbatim and paying for a decode.

(def should-cache-comment (c astree)
  (and comment-caching*
       astree
       (no (me))
       (live c)
       (~collapsed c)
       (isnt arg!id (string c!id)) ; the page's own item renders differently
       (> (since c!time) (* 1 min*))))

(def cached-comment-bytes (c whence indent showpar showon)
  (let key (comment-cache-key c whence indent showpar showon)
    (iflet (cached-key bytes) (comment-cache* c!id)
      (if (is cached-key key)
          (do (++ cc-hits*) bytes)
          (recache-comment c whence indent showpar showon key))
      (recache-comment c whence indent showpar showon key))))

(def recache-comment (c whence indent showpar showon key)
  (lets bytes (string->bytes (tostring (gen-comment-body c whence t indent showpar showon)))
    (= (comment-cache* c!id) (list key bytes))))

; Cache for the remainder of the current minute, hour, or day.

(def cc-timeout (t0)
  (let age (since t0)
    (+ t0 (if (< age hour*) (cc-time age min*)
              (< age day*)  (cc-time age hour*)
                            (cc-time age day*)))))

(def cc-time (age secs) (* (+ (trunc:/ age secs) 1) secs))

(def gen-comment-body (c whence astree indent showpar showon)
  (tag (td class 'default)
    (tag (div style "margin-top:2px; margin-bottom:-10px;")
      (spanclass comhead
        (itemline c whence)
        (deadmark c)
        (spanclass navs
          (when astree
            (rootlink c whence))
          (when (or (no astree) showpar)
            (parentlink c whence indent))
          (when (or (no astree) (headmatch "threads" whence))
            (unless (> indent 0)
              (contextlink c whence)))
          (when astree
            (prevlink c whence)
            (nextlink c whence))
          (let whenceid (string whence (if astree (+ "#" c!id)))
            (editlink c)
            (when (or (admin) (no astree))
              (flaglink c whenceid))
            (favelink c)
            (when (and (is indent 0) (op "item"))
              (announcelink c whenceid))
            (killlink c whenceid)
            (blastlink c whenceid)
            (deletelink c whenceid)
            (when astree
              (collapsebutton c))
            (collapselink c whenceid))
          (spanclass onstory
            (when showon
              (pr " | on: ")
              (let s (superparent c)
                (link (ellipsize s!title 50) (item-url s!id))))))))
    (br)
    (tag (div class (+ "comment" (if (and astree (collapsed c)) " noshow" "")))
      (if (or (~cansee c) (and (redacted c) (~author c) (~admin)))
          (pr (pseudo-text c))
          (tag (div class (string "commtext " (comment-class c)))
            (pr c!text)))
      (tag (div class 'reply)
        (when (and astree (cansee c))
          (para)
          (tag (font size 1)
            (if (and (~mem 'neutered c!keys)
                     (replyable c indent)
                     (comments-active c))
                (underline (replylink c whence)))))))))

; computes prev, next, root, and number of descendants for each
; comment.

(def comment-navs (tops)
  (lets nav (table)
    ((afn (sibs parent next-after root)
       (withs (vs   (keep cansee-descendant sibs) ; only the ones that render
               last (edge vs))
         (apply + 0 ; total of this sibling group
           (map (fn (j)
                  (let c (vs j)
                    (withs (prv (if (is j 0) parent ((vs (- j 1)) 'id))
                            nxt (if (>= j last) next-after ((vs (+ j 1)) 'id))
                            rt  (or root c!id) ; top-level: c is its own root
                            ; recurse: subtree's "next-after" is c's own next; root carries down
                            n   (+ 1 (self (ranked-kids c) c!id nxt rt))) ; 1 + descendants
                      (= (nav c!id) (obj root rt prev prv next nxt n n))
                      n))) ; this comment's subtree size
                (range 0 last)))))
     tops nil nil nil)))

(def cnav (c key (t comment-nav))
  (aand (comment-nav c!id) (it key)))

(def root-comment (c) (cnav c 'root))

(def prev-comment (c) (cnav c 'prev))

(def next-comment (c) (cnav c 'next))

(def clickylink (text (o url text) (o class 'clicky) (o aria-hidden t))
  (tag (a href url class class aria-hidden aria-hidden)
    (presc text)))

(def rootlink (c whence)
  (whenlet root (root-comment c)
    (unless (or (is root c!id)
                (is root c!parent))
      (when (cansee c) (pr bar*))
      (clickylink "root" (string whence "#" root)))))

(def parentlink (c whence (o indent 0))
  (pr bar*)
  (if (or (is indent 0) (is (string c!id) arg!id))
      (link "parent" (item-url c!parent))
      (clickylink "parent" (string whence "#" c!parent))))

(def contextlink (c whence)
  (whenlet s (superparent c)
    (pr bar*)
    (tag (a href (item-url s!id c!id)
            rel 'nofollow)
      (pr "context"))))

(def prevlink (c whence)
  (whenlet prev (prev-comment c)
    (unless (is prev c!parent)
      (pr bar*)
      (clickylink "prev" (string whence "#" prev)))))

(def nextlink (c whence)
  (whenlet next (next-comment c)
    (pr bar*)
    (clickylink "next" (string whence "#" next))))

(def collapsebutton (c)
  (pr " ")
  (tag (a class "togg clicky" id c!id n (cnav c 'n)
          href "javascript:void(0)")
    (pr (if (collapsed c) "[@(cnav c 'n) more]" "[–]"))))

; Admin-only: toggle whether this comment is collapsed by default for
; everyone.

(def collapselink (c whence)
  (when (admin)
    (pr bar*)
    (w/rlink (do (togglemem 'collapsed c!keys)
                 (save-item c)
                 whence)
      (pr "@(if (mem 'collapsed c!keys) 'un)collapse"))))

; For really deeply nested comments, caching could add another reply 
; delay, but that's ok.

; People could beat this by going to the link url or manually entering 
; the reply url, but deal with that if they do.

(= reply-decay* 1.8)   ; delays: (0 0 1 3 7 12 18 25 33 42 52 63)

(def replyable (c indent)
  (or (< indent 2)
      (> (item-age c) (expt (- indent 1) reply-decay*))))

(def replylink (i whence (o title 'reply))
  (link title (+ "reply?id=" i!id "&whence=" (urlencode whence))))

(newsop reply (id whence)
  (with (i      (safe-item id)
         whence (safe-goto whence))
    (if (only&comments-active i)
        (if user
            (addcomment-page i whence)
            (login-page 'both "You have to be logged in to comment."
                        {do (newslog 'comment-login)
                            (addcomment-page i whence)}))
        (pr "No such item."))))

(def comment-color (c)
  (if (> c!score 0) black (grayrange c!score)))

(defmemo grayrange (s)
  (gray (min 221 (round (expt (* (+ (abs s) 2) 900) .6)))))

; HN's commtext fade classes (in news.css): lightest text for the most
; downvoted, cdd for dead.

(def comment-class (c)
  (if (is arg!id (string c!id))
       "c00"
      (and (~live c) (~author c))
       "cdd"
      (gray-to-comment-class ((comment-color c) 'r))))

(def gray-to-comment-class (mono)
  (let x (as!string mono 16)
    (string "c" (if (len< x 2) "0") x)))

(defmemo score-from-comment-class ((o str "c00"))
  (let g (int (cut str 1) 16)
    (if (is g 0) 1
      (catch
        (for i -7 0
          (let c (int (cut (hexrep:grayrange i) 4) 16)
            (when (is g c)
              (throw i))))
        (assert nil "No such score for comment class @str")))))

; Threads

(def threads-url ((t user me))
  (string "threads?id=" user))

(newsop threads (id)
  (if id
      (threads-page id)
      (pr "No user specified.")))

(def threads-page (user)
  (if (profile user)
      (withs (title (+ user "'s comments")
              label (if (me user) "threads" title)
              here  (nexturl (threads-url user))
              moreurl [nexturl (threads-url user) _])
        (longpage (pagems) nil label title here
          (awhen (user-comments user)
            (let (start end numstart items) (paginate it threads-perpage*)
              (display-threads display-comments items label title here start end nil moreurl)))))
      (prn "No such user.")))

(def user-comments ((t user me))
  (keep cansee&~subcomment
        (w/loading-items 
          (comments user maxend*))))

(def display-threads (display comments label title whence
                      (o start 0) (o end threads-perpage*)
                      (o number) (o moreurl))
  (tab
    (display (cut comments start end) whence)
    (when end
      (let newend (+ end threads-perpage*)
        (when (and (aif maxend* (<= newend it) t)
                   (< end (len comments)))
          (spacerow 10)
          (row (tab (tr (td (hspace 0))
                        (td (hspace votewid*))
                        (tag (td class 'title)
                          (morelink display-threads
                                    display comments label title end newend
                                    number moreurl))))))))))

(def submissions ((t u me) (o n)) 
  (map item (firstn n (uvar u submitted))))

(def comments ((t u me) (o n))
  (keep acomment (submissions u n)))

(def stories ((t u me) (o n))
  (keep metastory (submissions u n)))
  
(def subcomment (c)
  (some [same-author _ c]
        (keep acomment&~deleted (ancestors c))))

(def ancestors (i)
  (trav i!parent out:item self:!parent:item))


; Submitted

(def submitted-url (user) (+ "submitted?id=" user))
       
(newsop submitted (id)
  (if (only&profile id)
      (submitted-page id)
      (pr "No such user.")))

(def submitted-page (user)
  (if (profile user)
      (with (label (+ user "'s submissions")
             here  (submitted-url user))
        (longpage (pagems) nil label label here
          (aif (keep cansee (stories user))
               (display-items it label label here))))
      (pr "No such user.")))


; RSS

(newsop rss () (w/me nil (rsspage)))

(newscache rsspage () 90 
  (rss-stories (retrieve perpage* live ranked-stories*)))

(def rss-stories (stories)
  (tag (rss version "2.0")
    (tag channel
      (tag title (pr this-site*))
      (tag link (pr site-url*))
      (tag description (pr site-desc*))
      (each s stories
        (tag item
          (let comurl (+ site-url* "/" (item-url s!id))
            (tag title    (presc s!title))
            (tag link     (presc (if (blank s!url) comurl s!url)))
            (tag comments (presc comurl))
            (tag description
              (cdata (link "Comments" comurl)))))))))


; User Stats

(newsop leaders () (leaderspage))

(= nleaders* 100)

(newscache leaderspage () (* 1 min*)
  (longpage (msec) nil "leaders" "Leaders" "leaders"
    (sptab
      (let i 0
        (tr (tdr) (td) (tdr "total") (if (admin) (tdr "avg")))
        (spacerow 10)
        (each u (firstn nleaders* (leading-users))
          (tr (tdr:pr (++ i) ".")
              (td (userlink u nil))
              (tdr:pr (karma u))
              (when (admin)
                (tdr:prt (only&num (update-avg u) 2 t t))))
          (if (is i 10) (spacerow 30)))))))

(= leader-threshold* 1)  ; redefined later

(def leading-users ()
  (sort (compare > [karma _])
        (users [and (> (karma _) leader-threshold*) (~admin _)])))

(adop editors ()
  (tab (each u (users [is (uvar _ auth) 1])
         (row (userlink u)))))

(adop users ()
  (paginated display-user (userlist) "users" "New Users"
             (pageurl "users") t
             [pageurl "users" (+ (curpage) 1)]
             5000 0))

(def display-user (n u whence)
  (prrow (lookup-uid u)
         (hspace 5)
         (len (keep metastory (submissions u)))
         (hspace 10)
         (len:comments u)
         (hspace 5)
         (userlink u)
         (text-age:user-age u))
  (spacerow 5)
  (flushout))

(defcache userlist (* 45 sec*)
  (sort (compare > lookup-uid) (users)))


(= update-avg-threshold* 0)  ; redefined later

(defbg update-avg (* 45 sec*)
  (unless (or (empty profs*) (no stories*))
    (only&update-avg (update-avg-user))))

(def update-avg (user)
  (do1 (= (uvar user avg) (comment-score user))
       (save-prof user)))

(def update-avg-user ()
  (rand-user [only&len> (uvar _ submitted) update-avg-threshold*]))

(def rand-user ((o test idfn))
  (rand-elt (loaded-users test)))

; Ignore the most recent 5 comments since they may still be gaining votes.  
; Also ignore the highest-scoring comment, since possibly a fluff outlier.

(def comment-score (user)
  (aif (avg-comments user)
       (avg (cdr (sort > (map !score (rem deleted it)))))
       nil))

(def avg-comments (user)
  (check (nthcdr 5 (comments user 50)) [len> _ 10]))


; Comment Analysis

; Instead of a separate active op, should probably display this info 
; implicitly by e.g. changing color of commentlink or by showing the 
; no of comments since that user last looked.

(newsop active () (active-page))

(newscache active-page () (* 10 min*)
  (listpage (msec) (actives) "active" "Active Threads"
            (pageurl "active") t
            [pageurl "active" (+ (curpage) 1)]))

(def actives ((o n maxend*) (o consider 2000))
  (rank-stories n consider (memo active-rank) shown))

(= active-threshold* (* 25 hour*))

(def active-rank (s)
  (sum [max 0 (- (/ active-threshold* min*) (item-age _))]
       (offspring s)))

(def family (i)
  (cons i (mappend family:item i!kids)))

(def offspring (i)
  (w/loading-items (cdr (family i))))


(newsop contro (h) (contro-page (or (safe-posint h) 48)))

(newscache contro-page (h) (* 10 min*)
  (listpage (msec) (contros h) "contro" "Controversial Threads"
            (pageurl "contro") t
            [pageurl "contro" (+ (curpage) 1)]))

(def age-cutoff (secs)
  [< (item-age _) (/ secs min*)])

(def contros (h (o n maxend*) (o consider 2000))
  (keep (andf (age-cutoff (* h hour*))
              [> (contro-rank _) 0])
        (rank-stories n consider (memo contro-rank) shown)))

(def contro-rank (s)
  (or (threadstd s) 0))


(newsop newcomments () (newcomments-page))

(newscache newcomments-page () (* 1 min*)
  (listpage (msec) (visible (firstn maxend* comments*))
            "comments" "New Comments"
            (pageurl "newcomments") nil
            [pageurl "newcomments" (+ (curpage) 1)]))


; Doc

(defop formatdoc
  (msgpage formatdoc* "Formatting Options"))

(= formatdoc-url* "formatdoc")

(= formatdoc* 
"Blank lines separate paragraphs.
<p>Text surrounded by asterisks is italicized. To get a literal
asterisk, use \\* or **.
<p> Text after a blank line that is indented by two or more spaces is
formatted as code.
<p> Urls become links, except in the text field of a submission.
<p> If your url gets linked incorrectly, put it in &lt;angle
brackets&gt; and it should work.<br><br>")


; Noprocrast

(def check-procrast ((t user me))
  (or (no user)
      (no (uvar user noprocrast))
      (let now (seconds)
        (unless (uvar user firstview)
          (reset-procrast user))
        (or (when (< (/ (- now (uvar user firstview)) min*)
                     (uvar user maxvisit))
              (= (uvar user lastview) now)
              (save-prof user)
              t)
            (when (> (/ (- now (uvar user lastview)) min*)
                     (uvar user minaway))
              (reset-procrast user)
              t)))))
                
(def reset-procrast (user)
  (= (uvar user lastview) (= (uvar user firstview) (seconds)))
  (save-prof user))

(def procrast-msg (whence (t user me))
  (let m (+ 1 (trunc (- (uvar user minaway)
                        (minutes-since (uvar user lastview)))))
    (pr "<b>Get back to work!</b>")
    (para "Sorry, you can't see this page.  Based on the anti-procrastination
           parameters you set in your profile, you'll be able to use the site 
           again in " (plural m "minute") ".")
    (para "(If you got this message after submitting something, don't worry,
           the submission was processed.)")
    (para "To change your anti-procrastination settings, go to your profile 
           by clicking on your username.  If <tt>noprocrast</tt> is set to 
           <tt>yes</tt>, you'll be limited to sessions of <tt>maxvisit</tt>
           minutes, with <tt>minaway</tt> minutes between them.")
    (para)
    (w/rlink whence (underline (pr "retry")))
    ; (hspace 20)
    ; (w/rlink (do (reset-procrast user) whence) (underline (pr "override")))
    (br2)))


; Reset PW

(defopg resetpw (resetpw-page))

(def resetpw-page ((o msg) (o subject (me)) (o checkpw t) (o oldpw) (o newpw))
  (minipage "Reset Password for @subject"
    (if msg
         (pr msg)
        (and (me subject) (blank my!email))
         (do (pr "First, please put a valid email address in your ")
             (underlink "profile" (user-url (me)))
             (pr ". Otherwise you could lose your account if you mistype
                  your new password.")))
    (br2)
    (urform (try-resetpw arg!oldpw arg!pw subject checkpw)
      (tab
        (when checkpw
          (row "Old Password:" (input 'oldpw oldpw 20 'password)))
        (row "New Password:" (input 'pw newpw 20 'password))
        (row "" (submit "Change"))))))

(def try-resetpw (oldpw newpw subject checkpw)
  (w/defs
    (def retry (msg)
      (flink {resetpw-page msg subject checkpw oldpw newpw}))
    (if (no (<= 8 (len newpw) 72))
         (retry "Passwords should be between 8 and 72 characters long.
                Please choose another.")
        (and checkpw (~check-pw subject oldpw))
         (retry "Current password incorrect. Please try again.")
         (do (set-pw subject newpw)
             (save-pws)
             (update-claim subject)
             "news"))))


; Scrubrules

(defopa scrubrules
  (scrub-page scrubrules*))

; If have other global alists, generalize an alist edit page.
; Or better still generalize vars-form.

(def scrub-page (rules (o msg nil))
  (minipage "Scrubrules"
    (when msg (pr msg) (br2))
    (uform (with (froms (lines arg!from)
                  tos   (lines arg!to))
             (if (is (len froms) (len tos))
                 (do (todisk scrubrules* (map list froms tos))
                     (scrub-page scrubrules* "Changes saved."))
                 (scrub-page rules "To and from should be same length.")))
      (pr "From: ")
      (tag (textarea name 'from 
                     cols (apply max 20 (map len (map car rules)))
                     rows (+ (len rules) 3))
        (apply pr #\newline (intersperse #\newline (map car rules))))
      (pr " To: ")
      (tag (textarea name 'to 
                     cols (apply max 20 (map len (map cadr rules)))
                     rows (+ (len rules) 3))
        (apply pr #\newline (intersperse #\newline (map cadr rules))))
      (br2)
      (submit "update"))))


; Abuse Analysis

(adop badsites ()
  (sptab 
    (row "Dead" "Days" "Site" "O" "K" "I" "Users")
    (each (site deads) (with (banned (banned-site-items)
                              pairs  (killedsites))
                         (+ pairs (map [list _ (banned _)]
                                       (rem (fn (d)
                                              (some [caris _ d] pairs))
                                            (keys banned-sites*)))))
      (let ban (car (banned-sites* site))
        (tr (tdr (when deads
                   (onlink (len deads)
                           (listpage (msec) deads
                                     nil (+ "killed at " site) "badsites" t))))
            (tdr (when deads (pr (round (days-since ((car deads) 'time))))))
            (td site)
            (td (w/rlink (do (set-site-ban site nil) "badsites")
                  (fontcolor (if ban gray!220 black) (pr "x"))))
            (td (w/rlink (do (set-site-ban site 'kill) "badsites")
                  (fontcolor (case ban kill darkred gray!220) (pr "x"))))
            (td (w/rlink (do (set-site-ban site 'ignore) "badsites")
                  (fontcolor (case ban ignore darkred gray!220) (pr "x"))))
            (td (each u (dedup (map by deads))
                  (userlink u nil)
                  (pr " "))))))))

(defcache killedsites (* 5 min*)
  (let bads (table [each-loaded-item i
                     (awhen (and (dead i) (sitename i!url))
                       (push i (_ it)))])
    (with (acc nil deadcount (table))
      (each (site items) bads
        (let n (len items)
          (when (> n 2)
            (= (deadcount site) n)
            (insort (compare > deadcount:car)
                    (list site (rev items))
                    acc))))
      acc)))

(defcache banned-site-items (* 5 min*)
  (table [each-loaded-item i
           (awhen (and (dead i) (check (sitename i!url) banned-sites*))
             (push i (_ it)))]))

; Would be nice to auto unban ips whose most recent submission is > n 
; days old, but hard to do because of lazy loading.  Would have to keep
; a table of most recent submission per ip, and only enforce bannnedness
; if < n days ago.

(adop badips ()
  (withs ((bads goods) (badips)
          (subs ips)   (sorted-badips bads goods))
    (sptab
      (row "IP" "Days" "Dead" "Live" "Users")
      (each ip ips
        (tr (td (let banned (banned-ips* ip)
                  (w/rlink (do (set-ip-ban ip (no banned))
                               "badips")
                    (fontcolor (if banned darkred) (pr ip)))))
            (tdr (when (goods|bads ip)
                   (pr (round (days-since 
                                (max (aif (car (goods ip)) it!time 0) 
                                     (aif (car (bads  ip)) it!time 0)))))))
            (tdr (onlink (len (bads ip))
                         (listpage (msec) (bads ip) nil (+ "dead from " ip) "badips")))
            (tdr (onlink (len (goods ip))
                         (listpage (msec) (goods ip) nil (+ "live from " ip) "badips")))
            (td (each u (subs ip)
                  (userlink u nil) 
                  (pr " "))))))))

(defcache badips (* 5 min*)
  (with (bads (table) goods (table))
    (each-loaded-item s
      (if (dead&commentable s)
          (push s (bads  s!ip))
          (push s (goods s!ip))))
    (list (zaptable rev bads)
          (zaptable rev goods))))

(def sorted-badips (bads goods)
  (withs (ips  (let ips (rem [len< (bads _) 2] (keys bads))
                (+ ips (rem [mem _ ips] (keys banned-ips*))))
          subs (table 
                 [each ip ips
                   (= (_ ip) (dedup (map by (+ (bads ip) (goods ip)))))]))
    (list subs
          (sort (compare > (memo [badness (subs _) (bads _) (goods _)]))
                ips))))

(def badness (subs bads goods)
  (* (/ (len bads)
        (max .9 (expt (len goods) 2))
        (expt (+ (days-since (aif (car bads) it!time 0))
                 1)
              2))
     (if (len> subs 1) 20 1)))


(edop flagged ()
  (display-selected-items [retrieve maxend* flagging _] "flagged"))

(def flagged (i) 
  (mem 'flagged i!keys))

(def flagging (i)
  (and (~mem 'nokill i!keys)
       (or (flagged i)
           (len> i!flags many-flags*))))

(edop killed ()
  (display-selected-items [retrieve maxend* dead _] "killed"))

(def display-selected-items (f whence)
  (display-items (f stories*) nil nil whence)
  (vspace 35)
  (color-stripe textgray)
  (vspace 35)
  (display-items (f comments*) nil nil whence))


; Rather useless thus; should add more data.

(adop badguys ()
  (tab (each u (sort (compare > [uvar _ created])
                     (users [ignored _]))
         (row (userlink u nil)))))

(adop badlogins ()  (logins-page bad-logins*))

(adop goodlogins () (logins-page good-logins*))

(def logins-page (source)
  (sptab (each (time ip user) (firstn 100 (rev (qlist source)))
           (row time ip user))))


; Stats

(adop optimes ()
  (sptab
    (tr (td "op") (tdr "avg") (tdr "med") (tdr "req") (tdr "total"))
    (spacerow 10)
    (each name (sort < newsop-names*)
      (tr (td name)
          (let ms (only&avg (qlist (optimes* name)))
            (tdr:prt (only&num ms 3 t t))
            (tdr:prt (only&num (only&med (qlist (optimes* name))) 3 t t))
            (let n (opcounts* name)
              (tdr:prt n)
              (tdr:prt (and n (num (/ (* n ms) 1000) 3 t t)))))))))

(defop topcolors 
  (minipage "Custom Colors"
    (tab 
      (each c (topcolors)
        (tr (td (pr "#" c)) (tdcolor (hex>color c) (hspace 30)))))))

(defcache topcolors (* 90 sec*)
  (dedup (map downcase (trues [uvar _ topcolor] (users)))))

; Forgot page

(def forgot-url (id)
  (if (goodname id)
      (string "forgot?id=" id)
      "forgot"))

(defhook login-form (afterward acct pw)
  (link "Forgot your password?" (forgot-url acct)))

(= forgot-msg* "Password reset email sent. If you don't see it, 
                you might want to check your spam folder.")

(def auth-fields (mode button-label acct pw (o show-forgot nil))
  (let prefix (if (is mode 'login) "login" "register")
    (tag (div class "form-field")
      (pr "<label class=\"form-label\" for=\"" prefix "-acct\">Username</label>")
      (pr "<input id=\"" prefix "-acct\" class=\"form-input\" type=\"text\" name=\"acct\" value=\""
          (tostring (presc (or acct "")))
          "\" autocorrect=\"off\" spellcheck=\"false\" autocapitalize=\"off\" autocomplete=\"username\" placeholder=\"yourname\""
          (if (is mode 'login) " autofocus" "")
          " required>"))
    (tag (div class "form-field")
      (tag (div class "form-label-row")
        (pr "<label class=\"form-label\" for=\"" prefix "-pw\">Password</label>")
        (when show-forgot
          (tag (a class "auth-forgot-link" href (forgot-url acct))
            (pr "Forgot password?"))))
      (pr "<input id=\"" prefix "-pw\" class=\"form-input\" type=\"password\" name=\"pw\" value=\""
          (tostring (presc (or pw "")))
          "\" autocomplete=\"" (if (is mode 'login) "current-password" "new-password")
          "\" placeholder=\"" (if (is mode 'login) "Enter your password" "At least 8 characters")
          "\" required>"))
    (when (is mode 'register)
      (tag (p class "form-hint")
        (pr "2–15 characters (letters, digits, dashes, or underscores). Password must be 8–72 characters.")))
    (tag (div class "form-actions is-full")
      (pr "<button class=\"" (if (is mode 'login) "btn-primary" "btn-secondary")
          " is-full\" type=\"submit\">" (tostring (presc button-label)) "</button>"))))

(def login-page (switch (o msg nil) (o afterward hello-page)
                        (o acct arg!acct) (o pw arg!pw) (o validate))
  (withs (both      (is switch 'both)
          gonly     (and (bound 'google-only-auth?) (google-only-auth?))
          err-msg   (or msg (and (bound 'google-oauth-error-msg) (google-oauth-error-msg arg!gerr)))
          goto-dest (if (acons afterward) (cadr afterward) (safe-goto arg!goto "/")))
    (minipage (if (is switch 'register) "Create account" "Sign in")
      (tag (div class (if (and both (no gonly)) "auth-shell" "auth-shell is-narrow"))
        (tag (div class "auth-head")
          (tag (h1 class "auth-title")
            (pr (if (is switch 'register)
                    (+ "Join " this-site*)
                    (+ "Welcome to " this-site*))))
          (tag (p class "auth-sub")
            (pr (if gonly
                    "One Google account signs you in across AllTheNews — Trader News, Venture News, ML News, and F1 News."
                    "Sign in to upvote stories, submit links, comment, and join live community chat."))))
        (when err-msg
          (tag (div class "auth-alert") (pr err-msg)))
        (if gonly
            (tag (div class "auth-card")
              (when (bound 'google-signin-button)
                (google-signin-button goto-dest))
              (tag (p class "form-hint")
                (pr "No passwords needed. Existing accounts are linked automatically via ")
                (tag (a href "https://allthenews.fyi") (pr "allthenews.fyi"))
                (pr ". By signing in, you agree to Odd Solutions Ltd's ")
                (tag (a href "https://allthenews.fyi/terms") (pr "Terms of Use"))
                (pr " and ")
                (tag (a href "https://allthenews.fyi/privacy") (pr "Privacy Notice"))
                (pr ".")))
            (do
              (when (bound 'google-signin-button)
                (google-signin-button goto-dest))
              (tag (div class (if both "auth-grid" "auth-grid is-single"))
                (when (in switch 'login 'both)
                  (tag (div class "auth-card")
                    (tag (h2 class "auth-card-title") (pr "Sign in"))
                    (tag (p class "auth-card-sub") (pr "Already have an account? Welcome back."))
                    (fnform {login-handler switch afterward}
                            {auth-fields 'login "Sign in" acct pw t}
                            (acons afterward))))
                (when (in switch 'register 'both)
                  (tag (div class "auth-card is-register")
                    (tag (h2 class "auth-card-title") (pr "Create account"))
                    (tag (p class "auth-card-sub") (pr "Takes ten seconds. No email required."))
                    (fnform {create-handler switch afterward}
                            {do (auth-fields 'register "Create account" acct pw nil)
                                (when (and validate recaptcha-widget)
                                  (tag (div class "auth-captcha")
                                    (recaptcha-widget)))}
                            (acons afterward)))))))))))

(newsop forgot (id)
  (minipage "Reset password"
    (tag (div class "auth-shell is-narrow")
      (tag (div class "auth-card")
        (tag (h1 class "auth-card-title") (pr "Reset your password"))
        (tag (p class "auth-card-sub")
          (pr "Enter your username and we'll email a recovery link to the address on your profile."))
        (aform (forgot-user arg!s)
          (tag (div class "form-field")
            (pr "<label class=\"form-label\" for=\"forgot-user\">Username</label>")
            (pr "<input id=\"forgot-user\" class=\"form-input\" type=\"text\" name=\"s\" value=\""
                (tostring (presc (or id "")))
                "\" autocorrect=\"off\" spellcheck=\"false\" autocapitalize=\"off\" placeholder=\"yourname\" autofocus required>"))
          (tag (div class "form-actions")
            (pr "<button class=\"btn-primary\" type=\"submit\">Send reset email</button>")
            (tag (a class "btn-ghost" href "login") (pr "Back to sign in"))))))))

(def forgot-user (user)
  (aif (~profile user)
        (msgpage "We couldn't find an account with that username." "Reset password")
       (check (uvar user email) ~blank)
        (do (changepw-email user it)
            (msgpage forgot-msg* "Reset password"))
        (msgpage
          (tostring
            (pr "Sorry, there's no email address in the profile so we"
                " can't send you a reset link.")
            (br2)
            (pr "You're welcome to contact us at @{site-email*}."
                " Assuming you're the account owner, there's usually"
                " something we can do."))
          "Reset password")))

(def changepw-email (user email)
  (send-email
    email
    "@this-site* Password Recovery"
    (tostring
      (prn "Someone (hopefully you) requested we reset your password"
           " for @user at @{this-site*}. Your password has not yet"
           " been changed. If you want to change it, please visit "
           (+ site-url* (flink {changepw-page user})
              "&fnop=passwd-reset."))
      (prn)
      (prn "If not, just ignore this message."))))

(def changepw-page (user (o msg))
  (minipage "Reset Password for @user"
    (tag (div class "auth-shell is-narrow")
      (tag (div class "auth-card")
        (tag (h1 class "auth-card-title") (pr "Set a new password"))
        (tag (p class "auth-card-sub") (pr "Account: " (presc user)))
        (when msg
          (tag (div class "auth-alert") (pr msg)))
        (arform (try-changepw user arg!pw)
          (tag (div class "form-field")
            (pr "<label class=\"form-label\" for=\"new-pw\">New password</label>")
            (pr "<input id=\"new-pw\" class=\"form-input\" type=\"password\" name=\"pw\" autocomplete=\"new-password\" placeholder=\"8–72 characters\" autofocus required>"))
          (tag (div class "form-actions")
            (pr "<button class=\"btn-primary\" type=\"submit\">Update password</button>")))))))

(def try-changepw (user newpw)
  (if (no (<= 8 (len newpw) 72))
      (flink {changepw-page user
               "Passwords should be between 8 and 72 characters long. 
                Please choose another."})
      (do (set-pw user newpw)
          (save-pws)
          "news")))


(newsop front (day) (front-page day))

(def front-page (day)
  (withs (ts    (safe-ymd day)
          ymd   (format-ymd ts)
          items (front-for-day ymd))
    (w/the listpage-body {front-page-menu ts}
      (listpage (msec) items ymd "@ymd front"
                (pageurl "front?day=@ymd") t
                [pageurl "front?day=@ymd" (+ (curpage) 1)]))))

(def front-page-menu (ts)
  (tag (div style (margin left 36px top 6px bottom 14px))
    (pr "Stories from " (format-mdy ts) " (UTC)")
    (tag (div style (margin top 9px))
      (awhen (english-list
               (tostring:datelink "day"   (add-ymd  0  0 -1 ts))
               (tostring:datelink "month" (add-ymd  0 -1  0 ts))
               (tostring:datelink "year"  (add-ymd -1  0  0 ts)))
        (pr "Go back a " it))
      (awhen (english-list
               (tostring:datelink "day"   (add-ymd  0  0  1 ts))
               (tostring:datelink "month" (add-ymd  0  1  0 ts))
               (tostring:datelink "year"  (add-ymd  1  0  0 ts)))
        (pr " Go forward a " it)))))

(def datelink (name ts)
  (when (valid-ymd ts)
    (spanclass hnmore
      (link name (+ "front?day=" (format-ymd ts))))))

(def valid-ymd (ts)
  (local-time::timestamp<= ts (today)))

(def safe-ymd (ymd)
  (or (errsafe (parse-ymd ymd))
      (add-ymd 0 0 -1 (today))))

(def difference (xs ys)
  (let in-ys (memtable ys)
    (each x xs
      (unless (in-ys x)
        (out x)))))

(def prior-day (ymd)
  (format-ymd (add-ymd 0 0 -1 (parse-ymd ymd))))

(def front-for-day (ymd)
  (aand ;(difference (front-on-day ymd)
        ;            (front-on-day (prior-day ymd)))
        (front-on-day ymd)
        (trues item it)))

(def front-on-day (ymd)
  (map car (parse-frontlog (read-frontlog ymd))))

(= frontlog-consider* 60) ; stories

(def read-frontlog ((o ymd (datestring)) (o n frontlog-consider*))
  (aand (file-exists (string frontdir* ymd))
        (rem blank (lines:filechars it))
        (map [firstn (+ 1 n) (readall _)] it)))

(def parse-frontlog (flog)
  (aand (counts (flat (map cdr flog)))
        (sort (compare > cadr) (tablist it))
        (map (fn ((id t0))
               (list id (/ t0 6.0)))
             it)))

(def frontlog (ids (o t0 (seconds)))
  (ensure-dir frontdir*)
  (w/appendfile o (string frontdir* (datestring))
    (w/stdout o
      (apply prs t0 ids)
      (prn))))


; Claim username

(def can-claim ()
  (bound 'curl-get)) ; load scrape.arc and log in

(newsop claim (id)
  (claim-page nil id))

(def claim-page ((o msg) (o subject))
  (minipage "Claim Username"
    (only&pr msg)
    (br2)
    (urform (try-claim arg!acct)
      (tab (row "Username (case sensitive):"
                (input 'acct subject 20))
           (row "" (submit "Claim"))))))

(def try-claim (u)
  (if (~goodname u)
       (flink {claim-page "Bad username." u})
      (~lookup-uid u)
       (flink {claim-page "No such username." u})
      (~check-claim u)
       (flink {claim-page (claim-msg u) u})
      (flink {resetpw-page nil u nil})))

(def claim-msg (u)
  (tostring
    (para "Put @(claim-code u) anywhere in the \"about\" field of your ")
    (tag (a href (hn-user-url u) target '_blank rel "noopener")
      (underline:pr "HN profile"))
    (pr ", then claim again to reset the password for @{u}.")
    (para "(Afterwards, you can remove @(claim-code u) from your profile.)")))

(or= name->code* (table))

(def claim-code (u)
  (or= (name->code* u) (rand-string 6 (digits))))

(def check-claim (u)
  (posmatch (claim-code u) (fetch-hn-profile u)))

(def update-claim (u (o yes t))
  (when (name->code* u)
    (set (user-key 'claimed u))
    (save-prof u)
    (wipe (name->code* u))))

(def fetch-hn-profile (u)
  (aand (can-claim) (hn-user-url u) (curl-get it)))

(def hn-user-url (u)
  (aand (goodname u) "@{hn-url*}/user?id=@u"))


; Expunge items

; Unlike delete (which just sets a flag and leaves the item on disk),
; expunging obliterates every trace of an item: the file, the in-memory
; caches, the votes cast on it, and the references to it in other
; users' profiles.

; Only safe for a leaf.  An item with kids (or, for a poll, parts) is
; the only thing holding those children in the tree, so removing it
; would orphan them; kill or delete those first.

(def expungeable (i)
  (and i (no i!kids) (no i!parts)))

(def expunge-item (i)
  (assert (expungeable i) "can't expunge @{i!id}; it still has children")
  (unlink-item i)      ; detach from its parent
  (unvote-item i)      ; undo the votes cast on it, and their karma
  (unregister-item i)  ; in-memory item caches and url indexes
  (forget-item i)      ; references in users' profiles
  (uncache-comment i!id)
  (pull i!id (item-ids* (item-bucket i!id)))
  (awhen (id-exists i!id)
    (rmfile it))
  (rewind-item-id i!id)
  i!id)

; Note for imported items: the scraper will happily re-import an
; expunged id on its next crawl.  Kill it there too (or dead it) if
; you want it to stay gone.

; Detaching from the parent is what actually removes the item from the
; site's structure; everything else is bookkeeping.

(def unlink-item (i)
  (whenlet p (and i!parent (item i!parent))
    (pull i!id p!kids)
    (pull i!id p!parts)
    (save-item p)
    (uncache-comment p!id)
    (save-item i)))

; Inverse of vote-for, for every voter at once.  We don't bother
; undoing the effects on the item's own score -- the item is about to
; cease to exist -- but karma lives on the author's profile, and each
; voter's vote record lives in their votes table and profile.

(def unvote-item (i)
  (let author (by i)
    (each vote i!votes
      (each (name n) (errsafe vote!5)  ; legacy votes have no effects
        (when (and author (is name 'karma))
          (-- (karma author) n)))
      (whenlet voter (uid->user* vote!2)
        (wipe ((votes voter) i!id))
        (pull [is _!1 i!id] (uvar voter votes))
        (save-votes voter)
        (save-prof voter)))
    (only&save-prof author))
  (pull [caris _ i!id] recent-votes*))

(def unregister-item (i)
  (wipe (items* i!id))
  (pull-item i stories*)
  (pull-item i comments*)
  (pull-item i ranked-stories*)
  (unregister-url i)
  (unregister-site-items i))

; Inverse of register-url.  Only clear the entry if it still points
; here; a later dupe submission may have taken the url over.

(def unregister-url (i (o url i!url))
  (unless (blank url)
    (let key (canonical-url url)
      (when (is (url->story* key) i!id)
        (wipe (url->story* key))))))

; Inverse of process-url/put-site-item.  An item can be indexed under
; several sites (its own url, that url's root site, and any url in its
; text), and its text may have been edited since it was indexed, so
; rather than try to rederive the sites, just sweep the table.

(def unregister-site-items (i)
  (each site (keys sitename->items* [mem i!id (sitename->items* _)])
    (pull i!id (sitename->items* site)))
  (save-site-items))

; Users point at items from four profile fields, so walk all of them.
; It has to be all: a stray id left in some user we never looked at
; would break their favorites page the next time they loaded it.  The
; cost is that every profile gets read in and stays in profs*.  Pass a
; narrower list of users if you know who could be referring to it.

(def forget-item (i (o users (users)))
  (awhen (uid->user* i!by)
    (pushnew it users))
  (each u users
    (whenlet p (profile u)
      (when (some [mem i!id (p _)] '(submitted hidden favorites collapsed))
        (pull i!id p!submitted)
        (pull i!id p!hidden)
        (pull i!id p!favorites)
        (pull i!id p!collapsed)
        (save-prof u)))))


(when (main)
  (nsv)
  ;(load-users)
  (if (readenv "SHARC_DAEMON" nil)
      (while t (sleep 3600))
      (main-repl)))
