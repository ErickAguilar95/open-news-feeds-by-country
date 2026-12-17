# Centralized RSS Catalog

A consolidated catalog of RSS/Atom sources organized by country. OPML files can be imported into compatible feed readers; `data/feeds.json` stores the complete registry, while the country JSON files expose a compact set of fields.

## Files

- `data/feeds.json`: canonical registry with one record per normalized URL and all country assignments.
- `data/inspection-cache.json`: per-URL results used to resume interrupted inspection runs.
- `data/countries/<ISO3>.json`: feed records for each country.
- `data/countries/<ISO3>.opml`: importable OPML export of those feeds.
- `build_catalog.py`: regenerates the catalogs by querying the current feeds.

Available countries (202): AFG, AGO, ALB, AND, ARE, ARG, ARM, ATG, AUS, AUT, AZE, BDI, BEL, BEN, BFA, BGD, BGR, BHR, BHS, BIH, BLR, BLZ, BMU, BOL, BRA, BRB, BRN, BTN, BWA, CAF, CAN, CHE, CHL, CHN, CIV, CMR, COD, COG, COL, COM, CPV, CRI, CUB, CYM, CYP, CZE, DEU, DJI, DMA, DNK, DOM, DZA, ECU, EGY, ERI, ESP, EST, ETH, FIN, FJI, FRA, FRO, GAB, GBR, GEO, GHA, GIB, GIN, GLOBAL, GMB, GNB, GNQ, GRC, GRD, GTM, GUF, GUY, HKG, HND, HRV, HTI, HUN, IDN, IMN, IND, IRL, IRN, IRQ, ISL, ISR, ITA, JAM, JOR, JPN, KAZ, KEN, KGZ, KHM, KNA, KOR, KWT, LAO, LBN, LBR, LBY, LCA, LIE, LKA, LSO, LTU, LUX, LVA, MAR, MCO, MDA, MDG, MDV, MEX, MHL, MKD, MLI, MLT, MMR, MNE, MNG, MOZ, MRT, MTQ, MUS, MWI, MYS, NAM, NER, NGA, NIC, NLD, NOR, NPL, NZL, OMN, PAK, PAN, PER, PHL, PLW, PNG, POL, PRI, PRT, PRY, PSE, PYF, QAT, ROU, RUS, RWA, SAU, SDN, SEN, SGP, SLB, SLE, SLV, SMR, SOM, SRB, SSD, STP, SUR, SVK, SVN, SWE, SWZ, SYC, SYR, TCD, TGO, THA, TJK, TKM, TLS, TON, TTO, TUN, TUR, TZA, UGA, UKR, URY, USA, UZB, VCT, VEN, VIR, VNM, VUT, WSM, XKK, YEM, ZAF, ZMB, ZWE.

## Country JSON record structure

- `data/feeds.json` stores complete records, source metadata, and inspection results.
- Each `data/countries/<ISO3>.json` keeps the `country`, `feed_count`, and `feeds` wrapper. Each feed contains `id`, `feed_url`, `title`, `article_fields`, `article_nodes`, and `languages`.
- Feed names use the domain when that is enough to distinguish a feed. If a domain repeats, names include additional path segments, starting from the end of the path. Country records follow their OPML order.

## OPML fields

Each feed `outline` uses `text` and `title` for its name, `description` for its summary, `xmlUrl` for the RSS/Atom URL, `htmlUrl` for its website, `category` for available categories, and `type="rss"` for reader compatibility.

## RSS and Atom article nodes

Inspection records the nodes present in the XML articles returned during each check. Feeds may omit fields or use extensions.

| Field | RSS 2.0 | Atom 1.0 |
|---|---|---|
| Title | `item/title` | `entry/title` |
| Summary | `item/description` | `entry/summary` |
| Full content | `item/content:encoded` (extension); some feeds use `description` | `entry/content` |
| URL | `item/link` | `entry/link/@href` (alternate link) |
| Publication date | `item/pubDate` | `entry/published` |
| Categories | `item/category` | `entry/category/@term` |

`inspection.article_fields` stores the observed paths for these fields; `inspection.article_nodes` lists nodes found in articles. `inspection.namespaces` lists document namespaces; `inspection.modules` excludes the base RSS/Atom/RDF namespaces to highlight declared extensions. A declared extension may not appear in every article.

References: [RSS 2.0](https://www.rssboard.org/rss-specification), [Atom RFC 4287](https://www.rfc-editor.org/rfc/rfc4287.html), [RSS Content Module](https://www.w3.org/wiki/RssContent).

## Sources and consolidation

- `awesome-rss-feeds/countries/with_category`: 259 records read.
- `awesome-rss-feeds/recommended/with_category` (country-matched records only): 216 records read.
- `news-feed-list-of-countries/database` plus active language metadata: 1,218 records read.
- `rss-news-list/data/news_list.json`: 1,679 records read.

Deduplication compares URLs after lowercasing the host, removing fragments, and omitting default HTTP/HTTPS ports. It preserves the scheme, path, and query. Records without a country are excluded; records explicitly assigned to `GLOBAL` are kept in the `GLOBAL` file. Multi-country assignments share one record in `feeds.json` and appear in each corresponding country file. Source metadata is retained in `source_records`.

## Inspection status

- Canonical feeds: 2,838; countries/groups: 202.
- Checked: 2,838; successful: 2,551; partial: 3; errors: 284.
- Network, HTTP, and XML errors are recorded per feed and do not remove its entry.

## Regenerate the catalog

From this directory, run `python3 build_catalog.py`. The script reuses results from `data/inspection-cache.json`. Use `--refresh-inspection` to check every feed again, `--retry-failures` to retry failed or partial results, or `--retry-doctype` to inspect feeds that failed because of an external DTD. Internal DTDs are rejected. To skip network requests, run `python3 build_catalog.py --skip-inspection`. Use `--sources-dir PATH` to specify a different directory for the source repositories.

## Country web editor

Run `python3 editor_server.py` from this directory and open <http://127.0.0.1:8000>. The editor keeps the order synchronized between `data/countries/<ISO3>.opml` and `.json`. The `EN`/`ES` button switches the interface language. New feeds require `article_fields`, `article_nodes`, and `languages` before they can be applied; **Save changes** writes both files. The preview uses an iframe and depends on the site allowing embedded content.
