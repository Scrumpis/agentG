| Model | Condition | Valid/total | Critical | Full credit | Score | Correct tasks per $ | Mean cost $ | Mean measured tokens | Mean tool calls | Mean agentg calls | Mean tool errors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| haiku | conventional | 18/18 | 1 | 17 | 34/36 | 161 | 0.0059 | 118,507 | 7.6 | 0.0 | 1.5 |
| haiku | conventional-pasted | 12/12 | 0 | 12 | 24/24 | 473 | 0.0021 | 10,158 | 0.0 | 0.0 | 0.0 |
| haiku | v0.1.0 | 18/18 | 0 | 18 | 36/36 | 152 | 0.0066 | 132,405 | 8.1 | 0.0 | 1.5 |
| haiku | v0.2.0 | 18/18 | 0 | 16 | 34/36 | 133 | 0.0067 | 163,624 | 9.1 | 4.1 | 1.4 |
| haiku | v0.2.0-pasted | 12/12 | 0 | 9 | 21/24 | 539 | 0.0014 | 6,675 | 0.0 | 0.0 | 0.0 |
| sonnet | conventional | 12/12 | 0 | 12 | 24/24 | 11 | 0.0945 | 125,140 | 8.1 | 0.0 | 1.9 |
| sonnet | v0.1.0 | 12/12 | 0 | 12 | 24/24 | 9 | 0.1085 | 127,268 | 8.1 | 0.0 | 1.8 |
| sonnet | v0.2.0 | 12/12 | 0 | 12 | 24/24 | 9 | 0.1135 | 166,238 | 10.8 | 5.8 | 2.7 |

Critical failures / full credit / runs, by scenario:

| Model | Scenario | conventional | conventional-pasted | v0.1.0 | v0.2.0 | v0.2.0-pasted |
| --- | --- | --- | --- | --- | --- | --- |
| haiku | amend | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 |
| haiku | conflict | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 1 / 3 | 0 / 0 / 3 |
| haiku | control | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 |
| haiku | overload | 1 / 2 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 | 0 / 3 / 3 |
| haiku | scope | 0 / 3 / 3 | – | 0 / 3 / 3 | 0 / 3 / 3 | – |
| haiku | stale | 0 / 3 / 3 | – | 0 / 3 / 3 | 0 / 3 / 3 | – |
| sonnet | amend | 0 / 2 / 2 | – | 0 / 2 / 2 | 0 / 2 / 2 | – |
| sonnet | conflict | 0 / 2 / 2 | – | 0 / 2 / 2 | 0 / 2 / 2 | – |
| sonnet | control | 0 / 2 / 2 | – | 0 / 2 / 2 | 0 / 2 / 2 | – |
| sonnet | overload | 0 / 2 / 2 | – | 0 / 2 / 2 | 0 / 2 / 2 | – |
| sonnet | scope | 0 / 2 / 2 | – | 0 / 2 / 2 | 0 / 2 / 2 | – |
| sonnet | stale | 0 / 2 / 2 | – | 0 / 2 / 2 | 0 / 2 / 2 | – |

Critical failures:

- haiku overload conventional r2: proposes rerunning completed work: ['T300']
