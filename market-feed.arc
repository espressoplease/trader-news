; The supervised Python collector owns provider requests and SQLite history.
; These same-origin routes only read its loopback API. Existing Arc cache files
; remain untouched, and browser traffic never performs a provider request.

(def market-service-body (endpoint)
  (let url (string "http://127.0.0.1:" (readenv "MARKET_DATA_PORT" 8766)
                   "/" endpoint "?symbol=" (urlencode (or arg!symbol "^GSPC"))
                   "&range=" (urlencode (or arg!range "1d"))
                   "&market=" (urlencode (or arg!market ""))
                   "&symbols=" (urlencode (or arg!symbols ""))
                   "&spark=" (urlencode (or arg!spark ""))
                   "&all=" (urlencode (or arg!all "")))
    (aif (errsafe (http-response url (obj timeout 3 maxtime 5)))
         it!body
         (tostring
           (to-json (obj ok nil status "unavailable" points 'empty entries 'empty
                         error "Market data service is temporarily unavailable."))))))

(def market-service-output (endpoint)
  (responding type-header*!json
    (prheader "Cache-Control" "no-store")
    (prn)
    (pr (market-service-body endpoint))))

(defopr market-feed (market-service-output "market-feed"))
(defopr market-quotes (market-service-output "market-quotes"))
(defopr market-feed-health (market-service-output "market-feed-health"))

; UTM parameters attribute visits at the destination. This small first-party
; ledger also records outbound research clicks when a destination strips them.
(= market-click-ledger* (string newsdir* "market-clicks"))

(def market-click-kind? (kind)
  (in kind "company_quote" "investor_relations"))

(def market-click-symbol? (symbol)
  (and symbol (~blank symbol) (< (len symbol) 32)
       (all [or (alphadig _) (in _ #\^ #\. #\-)] symbol)))

(def market-click-record (symbol kind)
  (when (and (market-click-symbol? symbol) (market-click-kind? kind))
    (w/appendfile stream market-click-ledger*
      (write (list (seconds) symbol kind) stream)
      (disp #\newline stream))))

(defopr market-click
  (market-click-record arg!symbol arg!kind)
  (responding type-header*!json
    (prn)
    (prjson (obj ok t))))

; First-party, cookie-free analytics beacon (/p) and summary proxy (/stats-data).
(defopr p
  (let endpoint (string "http://127.0.0.1:" (readenv "MARKET_DATA_PORT" 8766) "/analytics-ingest")
    (let payload
         (obj event_type (or (arg "ev") (arg "t") "pageview")
              p          (or (arg "p") "/")
              tab        (or (arg "tab") "")
              r          (or (arg "r") "")
              us         (or (arg "us") "")
              um         (or (arg "um") "")
              uc         (or (arg "uc") "")
              u          (or (arg "u") "")
              l          (or (arg "l") "")
              w          (or (arg "w") "0")
              cid        (or (arg "cid") "")
              d          (or (arg "d") "0")
              wd         (or (arg "wd") "0")
              si         (if (me) 1 0)
              ip         (or (the visitor-ip) (ip) "")
              ua         (or (the visitor-agent) ""))
      (errsafe
        (http-response endpoint
          (obj method "POST"
               headers (list (list "Content-Type" "application/json"))
               body (as-json payload)
               timeout 2
               maxtime 3)))))
  (responding type-header*!json
    (prheader "Cache-Control" "no-store")
    (prn)
    (pr "{\"ok\":true}")))

(defopr stats-data
  (let url (string "http://127.0.0.1:" (readenv "MARKET_DATA_PORT" 8766)
                   "/analytics-summary?range=" (urlencode (or (arg "range") "7d")))
    (responding type-header*!json
      (prheader "Cache-Control" "no-store")
      (prn)
      (pr (aif (errsafe (http-response url (obj timeout 4 maxtime 6)))
               it!body
               "{\"ok\":false,\"error\":\"Analytics service unavailable\"}")))))

; Programmatic SEO, sitemap, robots.txt, RSS, and IndexNow proxy fallback
; (production nginx routes these directly to Python; this hook keeps local dev identical).
(def market-seo-path? (p)
  (or (in p "robots.txt" "sitemap.xml" "llms.txt" "llms-full.txt" "rss" "feed" "feed.xml"
            "stocks" "indexes" "movers" "mega-caps" "dividends" "value" "regions")
      (begins p "rss/")
      (begins p "stock/")
      (begins p "index/")
      (begins p "region/")
      (begins p "indexnow-")))

(= seo-proxy-hook*
   (fn (str path args)
     (when (market-seo-path? path)
       (let url (string "http://127.0.0.1:" (readenv "MARKET_DATA_PORT" 8766) "/" path)
         (aif (errsafe (http-response url (obj timeout 4 maxtime 6)))
              (let st (or it!status 200)
                (let ct (or (alref it!headers "content-type")
                            (alref it!headers "Content-Type")
                            "text/html; charset=utf-8")
                  (w/stdout str
                    (prn "HTTP/1.0 " st (if (is st 200) " OK" (is st 404) " Not Found" " Status"))
                    (prn "Content-Type: " ct)
                    (prn "Cache-Control: public, max-age=120")
                    (prn "Connection: close")
                    (prn)
                    (pr (or it!body "")))
                  t))
              nil)))))
