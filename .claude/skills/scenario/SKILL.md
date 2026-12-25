---
name: scenario
description: Push a premise to its limit, then tie the resulting futures to signposts that settle within a year.
---
# Scenario

1. The user names a premise and pushes it as far as it goes. Ask "and then?" until it either
   changes character or contradicts itself. Do not soften it.
2. Write two to four structurally different futures, one paragraph each, plus `other`: none of
   these. Give `other` a prior of at least 0.15. The long run has usually been a surprise.
3. For each pair of futures, find a signpost: a question that settles within a year and that the
   two answer differently. A signpost all futures answer alike is useless.
4. Register each signpost through the forecast skill. Then write the set to a YAML file and run
   `python -m htpf scenarios <file>`:

```yaml
title: Where AI capability growth leads by 2032
scenarios:
  first: {prior: 0.4, story: ...}
  second: {prior: 0.4, story: ...}
  other: {prior: 0.2, story: None of these}
signposts:
  - question: q0010
    p: {first: 0.8, second: 0.2, other: 0.5}
```

5. Compare what the set implies for each open signpost with the user's own forecast on it. A large
   gap means the story and the numbers disagree. Ask which one the user actually believes.
