# Risk rules table (owner: Dilshodbek, Week 1)

Every rule used by `jeonse_shield/rules/risk_rules.py` must appear here with its official source.
Values marked **TBC** are placeholders until confirmed.

| Code | Rule | Threshold | Level | Source (document, page/article) |
|---|---|---|---|---|
| RATIO | (senior debt + deposit) ÷ market value | ≤70% safe · ≤80% caution · >80% danger (**TBC**) | varies | |
| FLAG_압류 | Seizure in 갑구 | present | danger | |
| FLAG_가압류 | Provisional seizure in 갑구 | present | danger | |
| FLAG_가처분 | Injunction in 갑구 | present | danger | |
| FLAG_신탁 | Trust registration | present | danger | |
| FLAG_경매개시결정 | Auction started | present | danger | |
| RECENT_OWNER_CHANGE | Owner changed recently | ≤90 days (**TBC**) | caution | |
| ILLEGAL_BUILDING | 위반건축물 in building register | present | caution (**TBC**) | |
| HUG_ELIGIBILITY | Deposit within HUG guarantee limit | per HUG criteria (**TBC**) | caution if not eligible | |

Note: senior debt uses the registered maximum claim amount (채권최고액), which is conservative.
