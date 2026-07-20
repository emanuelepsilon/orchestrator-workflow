# Agent Reliability Report

Repeatable orchestration checks across normal and controlled failure scenarios.

| Provider | Runs | Success | Domain recall | Mean latency | Model calls | Fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| template | 4 | 100% | 100% | 137.3 ms | 19 | 1 |

## Scenario Results

- **cross domain planning (template)**: PASS. Fault: none. Latency: 157.6 ms.
- **unavailable tool (template)**: PASS. Fault: unavailable_tool. Latency: 102.5 ms.
- **weak retrieval evidence (template)**: PASS. Fault: weak_retrieval. Latency: 119.9 ms.
- **invalid model response (template)**: PASS. Fault: invalid_model_response. Latency: 169.3 ms.
