"""Rule-based 'ask the data': turns a question into a metric, a breakdown and filters. No LLM, so it cannot invent a number."""
import re
METRICS = [("Repeat rate %", r"repeat|come back|2 or more|loyal"), ("On-time %", r"on.?time|late|punctual"), ("Refund rate %", r"refund"),
           ("Margin per order (Rs)", r"margin|profit|contribution|cash|\bcm\b"), ("AOV (Rs)", r"\baov\b|average order|basket"),
           ("Net GMV (Rs)", r"net gmv"), ("GMV (Rs)", r"\bgmv\b|sales|revenue"), ("Orders", r"orders?|how many|volume|busiest")]
DIMS = [("city", r"(by|per|which|each|across) (city|cities)"), ("store_id", r"(by|per|which|each|across) stores?"), ("hr", r"(by|per|which|each|across) hours?"),
        ("week_no", r"(by|per|which|each|across|over) (the )?weeks?|weekly|trend|over time"), ("experiment_group", r"by group|per group|free.?delivery (vs|versus|and|or)|control (vs|versus|and|or)|experiment"),
        ("band", r"night (vs|versus|and|or|compared) |day (vs|versus|and|or) |by band")]
CITIES = {"Bengaluru": r"bengaluru|bangalore|\bblr\b", "Mumbai": r"mumbai|bombay", "Gurugram": r"gurugram|gurgaon", "Hyderabad": r"hyderabad|\bhyd\b"}
def parse(q):
    q = q.lower(); metric = next((m for m, p in METRICS if re.search(p, q)), None)
    if metric is None: return None
    dim = next((d for d, p in DIMS if re.search(p, q)), None); f = {}
    c = [k for k, p in CITIES.items() if re.search(p, q)]
    if c: f["city"] = c
    if len(c) > 1 and dim is None: dim = "city"
    if dim != "band":
        if re.search(r"\bnights?\b|midnight", q): f["band"] = ["night"]
        elif re.search(r"\bday\b|daytime", q): f["band"] = ["day"]
    if dim != "experiment_group":
        if re.search(r"free.?delivery", q): f["experiment_group"] = ["free_delivery"]
        elif re.search(r"control", q): f["experiment_group"] = ["control"]
    f["week_no"] = list(range(1, 9)) if re.search(r"before launch|pre.?launch", q) else list(range(1, 17)) if re.search(r"all 16|all weeks|whole period", q) else list(range(9, 17))
    return metric, dim, f
