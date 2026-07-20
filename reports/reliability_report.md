# Agent Reliability Report

Repeatable orchestration checks across normal and controlled failure scenarios.

| Provider | Runs | Success | Domain recall | Mean latency | Model calls | Fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| template | 4 | 100% | 100% | 137.9 ms | 19 | 1 |
| ollama | 4 | 100% | 100% | 90183.8 ms | 19 | 1 |

## Scenario Results

- **cross domain planning (template)**: PASS. Fault: none. Latency: 177.4 ms.
- **unavailable tool (template)**: PASS. Fault: unavailable_tool. Latency: 108.1 ms.
- **weak retrieval evidence (template)**: PASS. Fault: weak_retrieval. Latency: 115.2 ms.
- **invalid model response (template)**: PASS. Fault: invalid_model_response. Latency: 151.1 ms.
- **cross domain planning (ollama)**: PASS. Fault: none. Latency: 126203.1 ms.
- **unavailable tool (ollama)**: PASS. Fault: unavailable_tool. Latency: 72356.6 ms.
- **weak retrieval evidence (ollama)**: PASS. Fault: weak_retrieval. Latency: 72380.9 ms.
- **invalid model response (ollama)**: PASS. Fault: invalid_model_response. Latency: 89794.7 ms.
