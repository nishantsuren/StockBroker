# Feed Sources Reference

## Scraping strategy
- `fetch_full_article: false` for `frequency_minutes <= 15` (headline/summary sufficient)
- `fetch_full_article: true` for `frequency_minutes >= 30` (full body needed for sentiment)

## Source weights
| Weight | Sources |
|---|---|
| 1.0 | Reuters, RBI, SEBI, FT, Federal Reserve, IMF |
| 0.9 | Business Standard, ET Economy |
| 0.8 | CNBC |
| 0.75 | Moneycontrol, MarketWatch |
| 0.7 | ET (general) |
| 0.4 | Reddit (future) |

Defined in `sentiment/weights.py` as prefix-match on feed name.

## Tier 1 — Indian News Sources
| Feed | Freq | Full Article |
|---|---|---|
| ET Markets | 10 min | No |
| ET Economy News | 15 min | No |
| ET Stocks | 10 min | No |
| ET Markets Expert View | 30 min | Yes |
| ET Commodities | 15 min | No |
| ET Industry News | 30 min | Yes |
| ET Politics | 30 min | Yes |
| ET International News | 30 min | Yes |
| ET Forex | 15 min | No |
| ET Bonds | 30 min | Yes |
| ET Banking/Finance | 30 min | Yes |
| ET Fintech & BFSI | 30 min | Yes |
| Moneycontrol Markets | 15 min | No |
| Moneycontrol Latest News | 15 min | No |
| Business Standard Markets | 15 min | No |
| Business Standard Economy | 30 min | Yes |

## Tier 2 — Global News Sources
| Feed | Freq | Full Article |
|---|---|---|
| Reuters Business | 10 min | No |
| Reuters Company News | 10 min | No |
| CNBC World Markets | 15 min | No |
| MarketWatch Top Stories | 15 min | No |
| FT Global Economy | 30 min | Yes |

## Tier 3 — Macro & Central Bank
| Feed | Freq | Full Article |
|---|---|---|
| Federal Reserve Press | 60 min | Yes |
| IMF News | 120 min | Yes |

> ET Industry News and ET Banking/Finance share feed ID `13352306` — identical articles. Cross-feed dedup in `FetchState` handles this.

> Reuters (`feeds.reuters.com`), Business Standard (403), and IMF (403) are currently **disabled** in the DB — blocked by their servers.
