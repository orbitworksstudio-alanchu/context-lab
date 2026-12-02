# Context selection evaluation: library-app

6 labelled cases, budget 700 tokens. Means across cases; pinned files excluded from precision and recall.

| Strategy | Precision | Recall | F1 | Budget use | Duplicate tokens |
|---|---|---|---|---|---|
| manifest | 0.505 | 1.000 | 0.668 | 0.879 | 0 |
| bm25-no-weights-no-dedupe | 0.412 | 0.945 | 0.573 | 0.909 | 383 |
| path-names-only | 0.747 | 0.778 | 0.748 | 0.569 | 0 |
| baseline-path-order | 0.167 | 0.417 | 0.237 | 0.931 | 378 |

## Per case (strategy: manifest)

| Case | Precision | Recall | Missed |
|---|---|---|---|
| E-1 | 0.500 | 1.000 | - |
| E-2 | 0.400 | 1.000 | - |
| E-3 | 0.500 | 1.000 | - |
| E-4 | 0.600 | 1.000 | - |
| E-5 | 0.429 | 1.000 | - |
| E-6 | 0.600 | 1.000 | - |
