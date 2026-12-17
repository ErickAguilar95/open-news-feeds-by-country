# Catálogo RSS centralizado

Catálogo consolidado de fuentes RSS/Atom, organizado por país. OPML permite importar feeds en lectores compatibles; `data/feeds.json` conserva el registro completo y los JSON por país exponen una selección compacta de campos.

## Archivos

- `data/feeds.json`: registro canónico, una ficha por URL normalizada, con todas las asignaciones de país.
- `data/inspection-cache.json`: resultados por URL que permiten reanudar consultas interrumpidas.
- `data/countries/<ISO3>.json`: fichas de feeds correspondientes al país.
- `data/countries/<ISO3>.opml`: exportación importable de esos mismos feeds.
- `build_catalog.py`: regenera catálogos consultando los feeds actuales.

Países disponibles (202): AFG, AGO, ALB, AND, ARE, ARG, ARM, ATG, AUS, AUT, AZE, BDI, BEL, BEN, BFA, BGD, BGR, BHR, BHS, BIH, BLR, BLZ, BMU, BOL, BRA, BRB, BRN, BTN, BWA, CAF, CAN, CHE, CHL, CHN, CIV, CMR, COD, COG, COL, COM, CPV, CRI, CUB, CYM, CYP, CZE, DEU, DJI, DMA, DNK, DOM, DZA, ECU, EGY, ERI, ESP, EST, ETH, FIN, FJI, FRA, FRO, GAB, GBR, GEO, GHA, GIB, GIN, GLOBAL, GMB, GNB, GNQ, GRC, GRD, GTM, GUF, GUY, HKG, HND, HRV, HTI, HUN, IDN, IMN, IND, IRL, IRN, IRQ, ISL, ISR, ITA, JAM, JOR, JPN, KAZ, KEN, KGZ, KHM, KNA, KOR, KWT, LAO, LBN, LBR, LBY, LCA, LIE, LKA, LSO, LTU, LUX, LVA, MAR, MCO, MDA, MDG, MDV, MEX, MHL, MKD, MLI, MLT, MMR, MNE, MNG, MOZ, MRT, MTQ, MUS, MWI, MYS, NAM, NER, NGA, NIC, NLD, NOR, NPL, NZL, OMN, PAK, PAN, PER, PHL, PLW, PNG, POL, PRI, PRT, PRY, PSE, PYF, QAT, ROU, RUS, RWA, SAU, SDN, SEN, SGP, SLB, SLE, SLV, SMR, SOM, SRB, SSD, STP, SUR, SVK, SVN, SWE, SWZ, SYC, SYR, TCD, TGO, THA, TJK, TKM, TLS, TON, TTO, TUN, TUR, TZA, UGA, UKR, URY, USA, UZB, VCT, VEN, VIR, VNM, VUT, WSM, XKK, YEM, ZAF, ZMB, ZWE.

## Estructura de cada ficha JSON

- `data/feeds.json` conserva fichas completas, metadatos de procedencia e inspección.
- Cada `data/countries/<ISO3>.json` conserva su envoltura `country`, `feed_count`, `feeds`; cada feed incluye `id`, `feed_url`, `title`, `article_fields`, `article_nodes` y `languages`.
- Los nombres usan el dominio cuando basta para distinguir el feed; si se repite, añaden segmentos de ruta desde el último hacia atrás. Las fichas por país siguen el orden de su OPML.

## Campos OPML

Cada `outline` de feed usa `text` y `title` para el nombre, `description` para el resumen, `xmlUrl` para la URL RSS/Atom, `htmlUrl` para el sitio web, `category` para categorías disponibles y `type="rss"` para compatibilidad con lectores.

## Nodos de artículos RSS y Atom

El sondeo registra nodos presentes en los artículos XML servidos en la consulta. Feeds pueden omitir campos o usar extensiones.

| Campo | RSS 2.0 | Atom 1.0 |
|---|---|---|
| Título | `item/title` | `entry/title` |
| Resumen | `item/description` | `entry/summary` |
| Nota completa | `item/content:encoded` (extensión); algunos feeds usan `description` | `entry/content` |
| URL | `item/link` | `entry/link/@href` (enlace alternativo) |
| Fecha de publicación | `item/pubDate` | `entry/published` |
| Categorías | `item/category` | `entry/category/@term` |

`inspection.article_fields` guarda rutas observadas para esos campos; `inspection.article_nodes` lista nodos observados en artículos. `inspection.namespaces` enumera namespaces del documento; `inspection.modules` excluye namespaces base RSS/Atom/RDF para destacar extensiones declaradas. Una extensión declarada no siempre se usa en cada artículo.

Referencias: [RSS 2.0](https://www.rssboard.org/rss-specification), [Atom RFC 4287](https://www.rfc-editor.org/rfc/rfc4287.html), [RSS Content Module](https://www.w3.org/wiki/RssContent).

## Fuentes y consolidación

- `awesome-rss-feeds/countries/with_category`: 259 registros leídos.
- `awesome-rss-feeds/recommended/with_category (solo coincidencias con país)`: 216 registros leídos.
- `news-feed-list-of-countries/database + active language metadata`: 1218 registros leídos.
- `rss-news-list/data/news_list.json`: 1679 registros leídos.

Deduplicación compara URL con host en minúsculas, fragmento eliminado y puerto HTTP/HTTPS predeterminado omitido. Conserva esquema, ruta y query. Los registros sin país se excluyen; códigos `GLOBAL` explícitos se conservan en archivo `GLOBAL`. Asignaciones múltiples comparten una ficha en `feeds.json` y aparecen en cada archivo de país correspondiente. Los metadatos de cada fuente se conservan en `source_records`.

## Estado del sondeo

- Feeds canónicos: 2838; países/grupos: 202.
- Consultados: 2838; correctos: 2551; parciales: 3; errores: 284.
- Los errores de red, HTTP o XML quedan registrados por feed; no eliminan su entrada.

## Regeneración

Desde este directorio, ejecutar `python3 build_catalog.py`. El script reusa resultados de `data/inspection-cache.json`; use `--refresh-inspection` para volver a consultar todo, `--retry-failures` para reintentar errores/parciales o `--retry-doctype` para volver a inspeccionar feeds con DTD externo. DTD internos se rechazan. Para omitir consultas de red: `python3 build_catalog.py --skip-inspection`. Se puede indicar otra ubicación de los repos fuente con `--sources-dir RUTA`.
