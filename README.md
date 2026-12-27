# Jiro Fujisawa

**[AI/ML × Commercial Excellence](https://jiro227097.github.io/Jiro227097/)** · [日本語](https://jiro227097.github.io/Jiro227097/?lang=ja)

I work in Commercial Operations in healthcare. I’m building PAI, a local AI assistant on my Mac. When a coding agent proposes a patch, **what would convince me to accept it?**

## Both versions count 12 units. Who gets today’s only shipment?

We ship in the order requests arrive. B orders first, with quantity to follow. A orders 3 units. B confirms 7. A revises its order to 5.

Both versions pass the first three tests. One sends A’s order first. It skipped the row with the missing quantity and lost B’s place in line.

[Try the synthetic example](https://jiro227097.github.io/Jiro227097/?lang=en#queue) or run the [Python script](https://github.com/Jiro227097/Jiro227097/blob/main/pai_order_check.py) locally with Python 3.8+ and the standard library.

```sh
python3 pai_order_check.py
```

The script checks every sequence of up to four rows using two customers and four possible quantity entries. The first version disagrees with a separate reference implementation in **288 of 4,681 cases**. The revision agrees in all **4,681**. That tells us how the code behaves within those bounds. The test runs no LLM.

I choose the problems and decide what I’m willing to rely on. AI agents help write and test the code. The five project repositories are private.

[Mac latency measurements](https://jiro227097.github.io/Jiro227097/?lang=en#mac) · [Marketing mix modeling](https://jiro227097.github.io/Jiro227097/?lang=en#mmm) · [CRM visit planning](https://jiro227097.github.io/Jiro227097/?lang=en#crm)
