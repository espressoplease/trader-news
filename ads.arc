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
   (obj enabled nil
        slots (list
                (obj id "smalldocs-feed"
                     placement "feed"
                     afterRank 5
                     sponsor "smalldocs"
                     market "trader"
                     label "Sponsored"
                     title "SmallDocs - Stop reading financial models in a cramped chat box"
                     body "Ask your coding agent to 'sdoc me this analysis' for prose, charts, slide decks, and live-formula spreadsheets in one browser document. Private by default, exportable to Excel, PDF, and PowerPoint."
                     cta "Try SmallDocs (2 months free) ->"
                     url "https://smalldocs.org/home?src=tradernews&slot=feed")
                (obj id "smalldocs-sidebar"
                     placement "sidebar"
                     sponsor "smalldocs"
                     market "trader"
                     label "Sponsored"
                     title "SmallDocs - An office suite for coding agents"
                     body "Turn research, cash-flow models, and earnings notes into interactive browser docs with live formulas and zero server uploads."
                     cta "Start 2 months free ->"
                     url "https://smalldocs.org/home?src=tradernews&slot=sidebar"))))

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

(def ad-safe-kind (k)
  (if (and (isa k 'string) (~blank k))
      (let s (cut k 0 (min (len k) 40))
        (if (all (fn (c) (or (alphadig c) (in c #\- #\_))) s) s "cta"))
      "cta"))

(def ad-record-click (slot (o kind "cta"))
  (when slot
    (w/lock ads-lock*
      (w/appendfile stream ads-click-ledger*
        (write (list (seconds) slot!id slot!placement (ad-safe-kind kind)) stream)
        (disp #\newline stream)))))

(defopr ad-click
  (iflet slot (ad-find-slot arg!id)
         (do (ad-record-click slot (or arg!kind "cta"))
             (if (ad-safe-url slot!url) slot!url "/advertise"))
         "/advertise"))

(defop ad-ping
  (whenlet slot (ad-find-slot arg!id)
    (ad-record-click slot (or arg!kind "interact")))
  (pr "ok"))

(def render-ad-link (slot class-name text)
  (let ext (ad-external-url? slot!url)
    (if ext
        (tag (a class class-name href (ad-click-href slot)
                target "_blank" rel "noopener noreferrer sponsored")
          (presc text))
        (tag (a class class-name href (ad-click-href slot))
          (presc text)))))

(def ad-card-open (id-attr class-name slot)
  (pr "<div")
  (when id-attr (pr " id=\"") (presc id-attr) (pr "\""))
  (pr " class=\"") (presc class-name) (pr "\"")
  (when (is slot!sponsor "smalldocs")
    (pr " data-sdoc-ad=\"") (presc (or slot!placement "sidebar")) (pr "\"")
    (pr " data-sdoc-market=\"") (presc (or slot!market "trader")) (pr "\"")
    (pr " data-sdoc-slot-id=\"") (presc (string (or slot!id ""))) (pr "\"")
    (pr " data-sdoc-click=\"") (presc (ad-click-href slot)) (pr "\"")
    (awhen (and (bound 'cohort-reach-label) (cohort-reach-label))
      (pr " data-sdoc-reach=\"") (presc it) (pr "\"")))
  (pr ">"))

(def ad-feed-slot-row (rank)
  (whenlet slot (some (fn (s) (if (is (or s!afterRank 5) rank) s)) (ads-slots "feed"))
    (tag (tr class "ad-feed-row")
      (tag (td colspan 3 class "ad-feed-cell")
        (ad-card-open nil "ad-card ad-card-feed" slot)
        (tag (div class "ad-card-top")
          (tag (span class "ad-badge") (presc (or slot!label "Sponsored")))
          (tag (a class "ad-why" href "/advertise") (pr "Advertise here")))
        (tag (div class "ad-card-title")
          (render-ad-link slot "ad-card-link" (or slot!title "")))
        (when (and slot!body (~blank slot!body))
          (tag (p class "ad-card-body") (presc slot!body)))
        (when (and slot!cta (~blank slot!cta))
          (tag (div class "ad-card-foot")
            (render-ad-link slot "ad-card-cta" slot!cta)))
        (pr "</div>")))))

(def ad-sidebar-card ()
  (whenlet slot (car (ads-slots "sidebar"))
    (ad-card-open "sponsor-sidebar" "ad-card ad-card-sidebar" slot)
    (tag (div class "ad-card-top")
      (tag (span class "ad-badge") (presc (or slot!label "Sponsored")))
      (tag (a class "ad-why" href "/advertise") (pr "Sponsor slot")))
    (tag (div class "ad-card-title")
      (render-ad-link slot "ad-card-link" (or slot!title "")))
    (when (and slot!body (~blank slot!body))
      (tag (p class "ad-card-body") (presc slot!body)))
    (when (and slot!cta (~blank slot!cta))
      (tag (div class "ad-card-foot")
        (render-ad-link slot "ad-card-cta" slot!cta)))
    (pr "</div>")))

(def advertise-reach-floor ()
  (let n (if (bound 'cohort-monthly-visits) (cohort-monthly-visits) 0)
    (if (>= n 10000) (* (trunc (/ n 1000)) 1000)
        (>= n 2000)  (* (trunc (/ n 500)) 500)
        15000)))

(def advertise-fmt-k (n)
  (if (bound 'cohort-format-commas)
      (cohort-format-commas n)
      (string n)))

(newsop advertise ()
  (let visits-floor (advertise-reach-floor)
    (let imp-floor (* visits-floor 2)
      (let visits-str (+ (advertise-fmt-k visits-floor) "+")
        (let imp-str (+ (advertise-fmt-k imp-floor) "+")
          (let reach-pill (string "Live audience: over " (advertise-fmt-k visits-floor) " traders & investors / mo")
            (longpage (pagems) nil "advertise" "Sponsor Trader News" "advertise"
      (tag (div class "advertise-page")
        (tag (div class "adv-hero")
          (tag (div class "adv-pill") (presc reach-pill))
          (tag h1 (pr "Sponsor Trader News"))
          (tag (p class "advertise-lead")
            (pr "Put your product in front of active equity analysts, traders, quants, and finance investors who check Trader News every day for market news and live index data. We run one 100% exclusive native sponsor at a time — zero banner clutter, zero ad networks."))
          (tag (div class "adv-hero-actions")
            (tag (a class "advertise-cta-btn" href "#reserve") (pr "Reserve a slot / Request mockup"))
            (tag (a class "adv-btn-ghost" href "#packages") (pr "View packages & rates"))))

        (tag (div class "adv-stats")
          (tag (div class "adv-stat")
            (tag (div class "adv-stat-val") (presc visits-str))
            (tag (div class "adv-stat-lbl") (pr "Monthly visits (30d live)")))
          (tag (div class "adv-stat")
            (tag (div class "adv-stat-val") (presc imp-str))
            (tag (div class "adv-stat-lbl") (pr "Viewable impressions / mo")))
          (tag (div class "adv-stat")
            (tag (div class "adv-stat-val") (pr "100%"))
            (tag (div class "adv-stat-lbl") (pr "Exclusive share of voice")))
          (tag (div class "adv-stat")
            (tag (div class "adv-stat-val") (pr "2"))
            (tag (div class "adv-stat-lbl") (pr "Native placements / visit"))))

        (tag (section class "adv-section")
          (tag (h2 class "adv-section-title") (pr "How your sponsorship appears"))
          (tag (p class "adv-section-sub")
            (pr "Every visitor sees two fast-loading, clearly labeled native sponsor cards — styled cleanly into the page rather than ignored like banner ads."))
          (tag (div class "advertise-grid")
            (tag (div class "advertise-card")
              (tag (div class "adv-slot-kicker") (pr "Placement 1 · Desktop & Mobile"))
              (tag h3 (pr "In-Feed Native Card"))
              (tag p (pr "Placed directly inside the daily front-page story feed right after the top 5 stories, where every reader scans headlines."))
              (tag (div class "adv-mockup")
                (tag (div class "ad-card")
                  (tag (div class "ad-card-top")
                    (tag (span class "ad-badge") (pr "Sponsored"))
                    (tag (span class "ad-why") (pr "Your Brand")))
                  (tag (div class "ad-card-title")
                    (tag (span class "ad-card-link") (pr "Your Product — One-line headline built for active investors")))
                  (tag (p class "ad-card-body")
                    (pr "Two concise sentences highlighting your core workflow edge, data coverage, or free trial offer."))
                  (tag (div class "ad-card-foot")
                    (tag (span class "ad-card-cta") (pr "Try it free ->"))))))
            (tag (div class "advertise-card")
              (tag (div class "adv-slot-kicker") (pr "Placement 2 · Desktop"))
              (tag h3 (pr "Markets Explorer Sidebar"))
              (tag p (pr "Pinned beside the interactive global indexes, stock charts, and company fundamentals explorer throughout every session."))
              (tag (div class "adv-mockup")
                (tag (div class "ad-card")
                  (tag (div class "ad-card-top")
                    (tag (span class "ad-badge") (pr "Sponsored"))
                    (tag (span class "ad-why") (pr "Exclusive Slot")))
                  (tag (div class "ad-card-title")
                    (tag (span class "ad-card-link") (pr "Your Product — High-intent sidebar card")))
                  (tag (p class "ad-card-body")
                    (pr "Always visible right beneath live S&P 500, Nasdaq, FTSE, and sector charts."))
                  (tag (div class "ad-card-foot")
                    (tag (span class "ad-card-cta") (pr "Learn more ->"))))))))

        (tag (section id "packages" class "adv-section")
          (tag (h2 class "adv-section-title") (pr "Simple, transparent flat rates"))
          (tag (p class "adv-section-sub")
            (pr "No auctions, no hidden fees. Every package includes 100% exclusive Share of Voice across both placements, free copy/mockup polish, and first-party click reporting."))
          (tag (div class "adv-pricing-grid")
            (tag (div class "adv-tier")
              (tag (div class "adv-tier-name") (pr "1-Week Exclusive Trial"))
              (tag (div class "adv-tier-price") (pr "$450") (tag span (pr " / week")))
              (tag (p class "adv-tier-desc") (pr "Low-friction way to test CTR and conversions on a live 7-day flight."))
              (tag (ul class "adv-tier-list")
                (tag li (pr "~7,500+ viewable native impressions"))
                (tag li (pr "100% exclusive across Feed + Sidebar"))
                (tag li (pr "First-party click count report"))
                (tag li (pr "Live within 24 hours")))
              (tag (a class "adv-btn-ghost adv-btn-full" href "#reserve") (pr "Test a week")))

            (tag (div class "adv-tier adv-tier-featured")
              (tag (div class "adv-tier-badge") (pr "Most Popular"))
              (tag (div class "adv-tier-name") (pr "Monthly Exclusive"))
              (tag (div class "adv-tier-price") (pr "$1,500") (tag span (pr " / month")))
              (tag (p class "adv-tier-desc") (pr "Own the entire site for 30 days (~$50 eCPM across 30,000+ impressions)."))
              (tag (ul class "adv-tier-list")
                (tag li (presc (+ imp-str " viewable native impressions")))
                (tag li (pr "100% exclusive Share of Voice"))
                (tag li (pr "Swap headlines & CTAs anytime"))
                (tag li (pr "Weekly first-party click reporting")))
              (tag (a class "advertise-cta-btn adv-btn-full" href "#reserve") (pr "Book monthly slot")))

            (tag (div class "adv-tier")
              (tag (div class "adv-tier-name") (pr "Dual-Site Network Bundle"))
              (tag (div class "adv-tier-price") (pr "$1,650") (tag span (pr " / month")))
              (tag (p class "adv-tier-desc") (pr "100% exclusive across both Trader News and Venture News (founders & VCs)."))
              (tag (ul class "adv-tier-list")
                (tag li (pr "All Trader News placements (15k+/mo)"))
                (tag li (pr "All Venture News + Funding Radar slots"))
                (tag li (pr "Reach active investors + startup founders"))
                (tag li (pr "Quarterly discounts available")))
              (tag (a class "adv-btn-ghost adv-btn-full" href "#reserve") (pr "Book dual bundle")))))

        (tag (section class "adv-section")
          (tag (h2 class "adv-section-title") (pr "Who converts best on Trader News"))
          (tag (div class "adv-pills-wrap")
            (tag (span class "adv-fit-pill") (pr "AI Equity Research & Copilots"))
            (tag (span class "adv-fit-pill") (pr "Market-Data & Filing APIs"))
            (tag (span class "adv-fit-pill") (pr "Brokerages & Options Platforms"))
            (tag (span class "adv-fit-pill") (pr "Quant & Backtesting Tools"))
            (tag (span class "adv-fit-pill") (pr "Portfolio & Dividend Trackers"))
            (tag (span class "adv-fit-pill") (pr "Alternative Investing"))
            (tag (span class "adv-fit-pill") (pr "Finance Newsletters & Training")))
          (tag (p class "adv-analytics-note")
            (pr "Want to verify live community activity? View our public ")
            (tag (a href "/analytics") (pr "real-time analytics page"))
            (pr " or explore our sister startup & VC feed at ")
            (tag (a href "https://venturenews.fyi/advertise" target "_blank" rel "noopener") (pr "venturenews.fyi/advertise"))
            (pr ".")))

        (tag (section id "reserve" class "advertise-note adv-form-box")
          (tag h2 (pr "Reserve a slot or request a free live mockup"))
          (tag (p class "adv-form-intro")
            (pr "Drop your details below and we'll reply the same day with open dates, a live preview of your card on Trader News, and a simple Stripe payment link."))
          (pr "<form method=\"post\" action=\"https://smallcrm.org/w/tradernews-venturenews-sponsors-ws_84aecf68-2d84-4f4d-8f75-45cfa7ac785b/f/sponsor-inquiry-73618af1-9709-4f94-8aef-aa988f36d6dd\" class=\"adv-form\">"
              "<input type=\"hidden\" name=\"_scrm_form\" value=\"sponsor-inquiry-73618af1-9709-4f94-8aef-aa988f36d6dd\">"
              "<input type=\"hidden\" name=\"prospects.target_site\" value=\"tradernews\">"
              "<div class=\"adv-form-row\">"
              "<label class=\"adv-field\"><span>Your name &amp; company *</span>"
              "<input type=\"text\" name=\"prospects.name\" required placeholder=\"Alex Rivera (Acme Finance)\"></label>"
              "<label class=\"adv-field\"><span>Work email *</span>"
              "<input type=\"email\" name=\"prospects.email\" required placeholder=\"alex@@acmefinance.com\"></label>"
              "</div>"
              "<div class=\"adv-form-row\">"
              "<label class=\"adv-field\"><span>Product URL</span>"
              "<input type=\"url\" name=\"prospects.contact_url\" placeholder=\"https://acmefinance.com\"></label>"
              "<label class=\"adv-field\"><span>Package interest</span>"
              "<select name=\"prospects.recommended_package\">"
              "<option value=\"tn_monthly_600\">Trader News Monthly Exclusive ($1,500/mo)</option>"
              "<option value=\"tn_weekly_175\">Trader News 1-Week Trial ($450/wk)</option>"
              "<option value=\"bundle_monthly_750\">Dual-Site Network Bundle ($1,650/mo)</option>"
              "<option value=\"bundle_weekly_240\">Dual-Site 1-Week Bundle ($500/wk)</option>"
              "</select></label>"
              "</div>"
              "<label class=\"adv-field\"><span>Preferred start week, headline idea, or questions</span>"
              "<textarea name=\"prospects.outreach_notes\" rows=\"3\" placeholder=\"e.g. Looking to start next Monday — happy to see a mockup first.\"></textarea></label>"
              "<div class=\"adv-form-actions\">"
              "<button type=\"submit\" class=\"advertise-cta-btn\">Request availability &amp; mockup</button>"
              "<span class=\"adv-or-email\">or email <a href=\"mailto:")
          (presc site-email*)
          (pr "?subject=Trader%20News%20Sponsorship\">")
          (presc site-email*)
          (pr "</a></span></div></form>"))))))))))
