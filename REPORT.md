# Task 4: Canary Rollout Controller

## When should a rollout stop?

A canary sends part of the traffic to a new version while the old one continues serving users. I compare both versions over the same two consecutive minutes. I ignore minutes 0 and 1 to let the release warm up. The first possible decision is at minute 3, using minutes 2 and 3.

For each route I check the share of requests returning 5xx, returning 4xx or taking more than 200 milliseconds. I also check 5xx across all routes. An announced 4xx change is excluded for its named route. I remove 63 identical repeat rows, normalize trailing slashes and skip gaps in the record. Missing minutes do not count as successful traffic.

## The rule

Stop at the first signal that meets all of these conditions.

- At least 100 requests reached the new version in the comparison, with at least three affected requests and some old-version traffic.
- The new rate exceeds 1.4 times the old rate and is at least one percentage point higher.
- The gap is at least four pooled standard errors. This extra check filters out some random variation when traffic is low.

Otherwise continue observing. A final “go on” means no stop signal appeared in the available data. It does not certify the release as safe.

## What worked and what was missed

Of six request limits, 20 through 100 tied for the fewest misses and false stops. I chose 100 because it required the most evidence among those tied options. At 150 requests one more incident slipped through. The selected rule caught eight bad releases and stopped zero good releases by mistake. These are tuning results on the same 40 runs, so performance on future releases is uncertain.

R30 affected some catalogue pages at night. R37 affected creator uploads. Neither produced a signal meeting every condition. A team should check individual pages, upload success and user reports before expanding traffic, especially on quiet routes. A person should decide whether to extend observation, pause the release or roll back when evidence is thin. The team should also verify that any declared change is intentional and test the rule on fresh releases before automating decisions.
