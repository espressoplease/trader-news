; Native sponsorship / advert placements with privacy-friendly click tracking.
;
; Drop a JSON file at `arc/news/ads.json` (or `./ads.json`) following
; `ads.example.json` to swap in paid sponsors without restarting the server.
; When no custom file is present, tasteful house sponsorship slots linking to
; `/advertise` are shown so placements are ready to sell immediately.

(= ads-click-ledger* (string newsdir* "ad-clicks")
   ads-lock*         (make-lock 27 "ads")
   ads-cache*        nil
   ads-cache-mtime*  nil
   ads-cache-path*   nil)

(= ads-default-config*
   (obj enabled t
        slots (list
                (obj id "feed-sponsor-1"
                     placement "feed"
                     afterRank 5
                     label "Sponsored"
                     title "Reach active traders and market-focused readers on Trader News"
                     body "Clean native placements inside the daily financial news feed and live Markets explorer — zero popups or third-party trackers."
                     cta "Sponsor Trader News →"
                     url "/advertise")
                (obj id "sidebar-sponsor-1"
                     placement "sidebar"
                     label "Sponsored"
                     title "Advertise on Trader News"
                     body "Put your brokerage, research platform, or financial tool in front of daily market readers."
                     cta "View sponsorship slots →"
                     url "/advertise"))))

(def ads-config-path ()
  (let runtime (string newsdir* "ads.json")
    (if (file-exists runtime) runtime
        (file-exists "ads.json") "ads.json"
        nil)))

(def ads-config ()
  (let path (ads-config-path)
    (if (no path)
        ads-default-config*
        (let mt (errsafe (modtime path))
          (if (and ads-cache* (is path ads-cache-path*) (is mt ads-cache-mtime*))
              ads-cache*
              (aif (errsafe (load-json path))
                   (= ads-cache* it
                      ads-cache-path* path
                      ads-cache-mtime* mt)
                   ads-default-config*))))))

(def ads-enabled ()
  (let cfg (ads-config)
    (and cfg (isnt cfg!enabled 'false) cfg!enabled)))

(def ads-slots ((o placement))
  (when (ads-enabled)
    (let slots (or ((ads-config) 'slots) nil)
      (if placement
          (keep (fn (s) (is s!placement placement)) slots)
          slots))))

(def ad-find-slot (id)
  (when id
    (some (fn (s) (if (is s!id id) s)) (ads-slots))))

(def ad-safe-url (url)
  (and (isa url 'string)
       (~blank url)
       (or (begins url "/")
           (begins url "https://")
           (begins url "http://"))))

(def ad-click-href (slot)
  (string "/ad-click?id=" (urlencode (string slot!id))))

(def ad-external-url? (url)
  (and (isa url 'string)
       (or (begins url "https://") (begins url "http://"))))

(def ad-record-click (slot)
  (when slot
    (w/lock ads-lock*
      (w/appendfile stream ads-click-ledger*
        (write (list (seconds) slot!id slot!placement) stream)
        (disp #\newline stream)))))

(defopr ad-click
  (iflet slot (ad-find-slot arg!id)
         (do (ad-record-click slot)
             (if (ad-safe-url slot!url) slot!url "/advertise"))
         "/advertise"))

(def render-ad-link (slot class-name text)
  (let ext (ad-external-url? slot!url)
    (if ext
        (tag (a class class-name href (ad-click-href slot)
                target "_blank" rel "noopener noreferrer sponsored")
          (presc text))
        (tag (a class class-name href (ad-click-href slot))
          (presc text)))))

(def ad-feed-slot-row (rank)
  (whenlet slot (some (fn (s) (if (is (or s!afterRank 5) rank) s)) (ads-slots "feed"))
    (tag (tr class "ad-feed-row")
      (tag (td colspan 3 class "ad-feed-cell")
        (tag (div class "ad-card ad-card-feed")
          (tag (div class "ad-card-top")
            (tag (span class "ad-badge") (presc (or slot!label "Sponsored")))
            (tag (a class "ad-why" href "/advertise") (pr "Advertise here")))
          (tag (div class "ad-card-title")
            (render-ad-link slot "ad-card-link" (or slot!title "")))
          (when (and slot!body (~blank slot!body))
            (tag (p class "ad-card-body") (presc slot!body)))
          (when (and slot!cta (~blank slot!cta))
            (tag (div class "ad-card-foot")
              (render-ad-link slot "ad-card-cta" slot!cta))))))))

(def ad-sidebar-card ()
  (whenlet slot (car (ads-slots "sidebar"))
    (tag (div id "sponsor-sidebar" class "ad-card ad-card-sidebar")
      (tag (div class "ad-card-top")
        (tag (span class "ad-badge") (presc (or slot!label "Sponsored")))
        (tag (a class "ad-why" href "/advertise") (pr "Sponsor slot")))
      (tag (div class "ad-card-title")
        (render-ad-link slot "ad-card-link" (or slot!title "")))
      (when (and slot!body (~blank slot!body))
        (tag (p class "ad-card-body") (presc slot!body)))
      (when (and slot!cta (~blank slot!cta))
        (tag (div class "ad-card-foot")
          (render-ad-link slot "ad-card-cta" slot!cta))))))

(newsop advertise ()
  (longpage (pagems) nil "advertise" "Advertise" "advertise"
    (tag (div class "advertise-page")
      (tag h1 (pr "Advertise on Trader News"))
      (tag (p class "advertise-lead")
        (pr "Trader News connects you with a focused readership tracking global markets, macro commentary, and company-specific news every day."))
      (tag (div class "advertise-grid")
        (tag (div class "advertise-card")
          (tag h2 (pr "In-feed native sponsor"))
          (tag p (pr "A clean, clearly labeled card placed directly inside the daily front-page story feed after the top 5 stories — visible on both desktop and mobile.")))
        (tag (div class "advertise-card")
          (tag h2 (pr "Markets explorer sidebar"))
          (tag p (pr "A dedicated sponsor card positioned alongside the interactive global indexes, stock charts, and company fundamentals explorer."))))
      (tag (div class "advertise-note")
        (tag h2 (pr "Editorial & privacy standards"))
        (tag p (pr "All sponsorships are native, fast-loading, and clearly labeled Sponsored. We do not run intrusive popups or third-party ad-tracking scripts, and we provide simple first-party click reporting."))
        (tag (p class "advertise-cta-row")
          (tag (a class "advertise-cta-btn"
                  href (+ "mailto:" site-email* "?subject=Trader%20News%20Sponsorship"))
            (pr "Inquire at " site-email*)))))))
