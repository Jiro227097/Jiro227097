# Jiro Fujisawa

**Applied AI & Commercial Analytics** · [Interactive portfolio](https://jiro227097.github.io/Jiro227097/) · [日本語](https://jiro227097.github.io/Jiro227097/?lang=ja)

I led hematology sales teams in Japan. Now I work in Commercial Operations in healthcare, building the tools I wanted when I had to [plan field visits](https://jiro227097.github.io/Jiro227097/?lang=en#crm) and allocate a marketing budget.

## Selected engineering projects

These three Python studies use synthetic data. Each repository includes the generator, tests and instructions to reproduce the results.

| Project | What I learned |
| --- | --- |
| **[Entity resolution](https://github.com/Jiro227097/branch-match-lab)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#match) · [CI](https://github.com/Jiro227097/branch-match-lab/actions/workflows/benchmark.yml) | In a stress test on 800 Japanese branch records, a stricter address rule prevented **7 false matches** but added **134 manual reviews**. Who has time to check them? |
| **[Bayesian marketing mix](https://github.com/Jiro227097/pymc-marketing-mix)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#mmm) · [CI](https://github.com/Jiro227097/pymc-marketing-mix/actions/workflows/reproduce.yml) | Only **6 of 51** budget splits fell inside the convex hull of video and social spend in the PyMC training data. I’d pilot a shift in a few regions first. |
| **[Hybrid RAG](https://github.com/Jiro227097/hybrid-rag-lab)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#rag) · [CI](https://github.com/Jiro227097/hybrid-rag-lab/actions/workflows/benchmark.yml) | I asked for a cancellation fee and got a **16-hour deadline**. I kept the ranking model and added a check for whether the clause supports the requested fact. |

The [Jev adapter](https://github.com/Jiro227097/branch-match-lab/blob/main/jev.py) is experimental. All matching results use the local model. No live Jev requests were made.

## PAI on my Mac

I’m building a local AI assistant. In [one recorded run](https://jiro227097.github.io/Jiro227097/?lang=en#mac), the first token arrived after **1.59 seconds**. I waited **91.64 seconds** for the first readable text. I report both.

### Both versions pass the first three tests. Who gets the shipment?

B orders first and confirms the quantity after A places an order. Both implementations count 12 units. One skips B’s incomplete row and gives A the first shipment.

[Try the example](https://jiro227097.github.io/Jiro227097/?lang=en#queue) or save [pai_order_check.py](https://github.com/Jiro227097/Jiro227097/blob/main/pai_order_check.py) and run it with Python 3.8+ and the standard library.

```sh
python3 pai_order_check.py
```

For two customers, four possible quantity entries and up to four rows, the original code disagrees with an independent reference in **288 of 4,681 cases**. The revision agrees in all 4,681. This checks the queue logic without calling an LLM.

---

I choose the problems and set the acceptance criteria. AI agents help me compare designs, write code and find counterexamples. The three studies above are public. Five other project repositories, including PAI, remain private.
