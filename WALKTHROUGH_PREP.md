# Walkthrough prep (20 minutes, 50% of your score)

Open the dashboard and the SQL while you talk. Say "I checked this by ..." only where it is true for you.

## Cleaning
**Why add 5h30 to the Z timestamps?** They are UTC. Night is defined in IST, and a 20:00Z order is 01:30 IST, a night order. 102,224 raw rows were UTC. Without the fix, night and day would be mixed up.
**How did you find duplicates, and which row did you keep?** Same order ID and status. After fixing city and time, copies were identical, so which one is kept doesn't matter. 3,702 removed, 3,477 of them delivered. The check `conflicting_dups` in `analysis.sql` returns 0.
**Why are refunds handled that way?** Refunds are negative rows with an `-R` ID suffix. I strip the suffix, link to the parent order and use the parent's time, so a refund to a night order stays a night refund.
**Why only delivered orders?** The brief says so; cancelled orders earned nothing and cost no rider.

## Margin
**Write the margin formula.** 0.22 × (GMV − discount) + delivery fee, minus rider cost for that hour, minus ₹7 packaging, minus the night store cost.
**How is store cost handled?** ₹2,300 × night-enabled stores × every night since launch, even nights without orders (16 stores × 56 nights). Then divided across night orders. That is ₹70 per order, and it is why night loses money.
**Why aren't refunds in the margin?** The cost sheet formula omits them, so I followed it. With refunds: −₹34.44 night, ₹86.76 day. The conclusion doesn't change, and there is a dashboard checkbox.
**Before store cost, is night profitable?** Yes, about ₹49 per order, similar to day. The problem is the fixed store cost spread over about 33 orders per store-night against about 47 needed at today's mix of free and paid orders (about 37 if everyone paid the fee).

## Experiment
**Was randomisation OK?** Group sizes are 21,098 and 20,902, and pre-launch orders per user were 3.408 against 3.414 (CI −0.065 to 0.052).
**What's the result?** 0.747 against 0.650 night orders per assigned user, +14.85%. Assigned users include those with no orders (otherwise bias).
**Is the lift real, and will it last?** It is real on average (CI +0.067 to +0.126). It shrinks from 36.6% in week 1 to 7.5% in week 7 and about 0 in week 8. The week 8 estimate alone is noisy, so say "mostly faded", not "gone".
**Why end the waiver if orders rise?** Each free night order earns ₹37 before store cost against ₹62 paid. Per assigned user, margin falls ₹8.77 across all orders (CI 2.53 to 15.02).
**What can go wrong?** Ending it may cut orders. Eight weeks is short. Store closures were not tested. Free delivery didn't affect day orders (DiD +0.005, CI −0.001 to 0.011).

## AI judgment
Be specific: what Claude wrote, what you re-ran or recalculated yourself, and the two errors found (JOIN alias, refund sign in the cross-check). Add one you found yourself.

## Likely curveballs
- *"What if night store cost were ₹1,500?"* Change `NIGHT_STORE_COST` in `app.py`: about ₹46 per order rather than ₹70, which puts night margin near +₹3. So the decision depends heavily on this input, and you should say so.
- *"Why is Hyderabad the worst?"* About 23 orders per store-night against 37 to 48 needed. Volume is the problem, not unit margin (about ₹50, like the other cities).
- *"Show me the heatmap."* Night hours are negative everywhere, deepest in Hyderabad and Gurugram.
- *"Why not ML?"* Nothing in the brief needs a prediction. The forecast is a simple level-and-weekday model, 3.7% backtest error against 3.9% for the naive one.
