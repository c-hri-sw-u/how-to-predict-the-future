---
name: scan
description: Build the monthly longlist of candidate developments. Use at the start of a month.
---
# Scan

Argument: the month, `YYYY-MM`. The beat is defined in METHOD.md.

1. Run `python -m htpf new-month <month>` if the folder does not exist.
2. Ask for the user's own list first, at least five items from memory. Write those down
   before any search, with today's date as `noticed`. If they have none, record that.
3. Start four `scout` agents in parallel, one per lens: slow variables, primary documents,
   elsewhere, headlines. Give each the beat and the month, not the user's list.
4. Merge into 12 to 15 candidates in `months/<month>/candidates.yaml`. Join duplicates. Keep
   at least four trends. Show the user which lens found each.
5. The user picks five and sets `p_3m` and `p_12m` on **every** candidate, including the ones
   passed over. Do not suggest numbers.
6. Where a listed asset should react, the user may fill in `asset` now, before the news breaks.
7. Run `python -m htpf register-month <month>`, then `python -m htpf check`.
