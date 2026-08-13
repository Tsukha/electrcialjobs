# Source support

Policy and technical review performed 13 August 2026. The collector identifies itself, uses bounded timeouts, makes one listing request per enabled source per update, and does not bypass authentication, CAPTCHAs, access controls, or rate limits.

| Source | Status | Reason |
|---|---|---|
| Jobs.ge | Enabled | Public, server-rendered vacancy list with advertised RSS links. `robots.txt` permits public paths, disallows `/data/clients/`, and requests a 5-second crawl delay. The collector never requests the disallowed path. |
| HR.ge | Enabled | `robots.txt` allows all paths and advertises a public sitemap/API. Public vacancy search pages are server-rendered. Response headers advertise a 20 requests/minute limit; this app uses one request per update. |
| CV.ge | Disabled | Same public HR platform and API family. Disabled to avoid duplicate traffic while HR.ge is enabled; deduplication support is ready for future activation. |
| MyJobs.ge | Disabled | No stable public feed or endpoint was verified; `robots.txt` returned 404 during review. |
| Jobs.ss.ge | Disabled | `robots.txt` allows crawling and publishes a jobs sitemap, but a reliable dedicated vacancy parser has not yet been verified. |
| Jobs.on.ge | Disabled | Public pages are crawlable outside protected paths, but no stable vacancy feed/parser was verified. |

Website terms can change. Re-check this document and each source's policies before distributing or running the collector at scale.
