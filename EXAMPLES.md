# Examples

Real-world code showing each principle. Each example is what coding agents commonly do (more complexity) versus the simpler move (less). The "complex" version is never *wrong* — it's a textbook pattern applied too early.

---

## 1. Complexity is the enemy

### Example: a feature by adding a layer

**Request:** "Add retry to the fetch."

**❌ More complexity (a new layer)**

```python
class RetryPolicy:
    def __init__(self, max_attempts=3, backoff=2.0, jitter=True, retry_on=(Exception,)):
        self.max_attempts = max_attempts
        self.backoff = backoff
        self.jitter = jitter
        self.retry_on = retry_on

class RetryingFetcher:
    def __init__(self, fetcher, policy: RetryPolicy):
        self.fetcher = fetcher
        self.policy = policy

    def fetch(self, url):
        # ~50 lines of policy evaluation wrapping a one-line call
        ...
```

**✅ Same capability, no new layer**

```python
def fetch(url, attempts=3):
    for i in range(attempts):
        try:
            return _get(url)
        except TransientError:
            if i == attempts - 1:
                raise
            time.sleep(2 ** i)
```

The policy object, the wrapper class, and the strategy seam are complexity you added to do one thing. If a second caller ever genuinely needs a different policy, *then* extract it — not before.

---

## 2. You have never refactored enough

### Example: the same fact in several places

**❌ Three copies + a reconciler to pick between them**

```python
def price_with_tax_us(p):  return round(p * 1.07, 2)
def price_with_tax_eu(p):  return round(p * 1.20, 2)
def price_with_tax_jp(p):  return round(p * 1.10, 2)

def price_with_tax(p, region):
    if region == "us":   return price_with_tax_us(p)
    elif region == "eu": return price_with_tax_eu(p)
    elif region == "jp": return price_with_tax_jp(p)
    raise ValueError(region)
```

**✅ Collapse to one source of truth**

```python
TAX = {"us": 0.07, "eu": 0.20, "jp": 0.10}

def price_with_tax(p, region):
    return round(p * (1 + TAX[region]), 2)
```

The win isn't the line count — it's that the **reconciler that picked the function is now gone**, so the copies can't drift out of sync. Adding a region is one dict entry, not a new function plus a new branch. Before deleting the old three, grep their callers and point them here.

---

## 3. Wide interfaces mean your abstraction is wrong

### Example: the parameter pile

**❌ Wide interface (the boundary is wrong)**

```python
def send_email(to, subject, body, cc, bcc, reply_to, html, attachments, priority, retries):
    ...

# every caller: send_email(addr, subj, text, None, None, None, True, [], "normal", 3)
```

**✅ Fix the boundary**

```python
@dataclass
class Email:
    to: str
    subject: str
    body: str
    cc: list[str] = field(default_factory=list)
    html: bool = True

def send(email: Email, *, retries: int = 3):
    ...
```

The five-argument smell told you `send_email` was carrying two concerns — *what to send* and *how to deliver it*. One well-shaped value for the message; delivery options live with the sender. Don't just sweep the args into `**kwargs` — that hides the width, it doesn't fix it.

---

## 4. Understand the whole stack — nothing is magic

### Example: assuming the shape instead of looking

**Request:** "Store the user's plan from the billing API."

**❌ Assume the response shape**

```python
resp = billing.get_subscription(uid)
save_plan(uid, resp["plan"]["name"])   # KeyError in prod — it's actually resp["data"]["plan_id"]
```

**✅ Look first, then code**

```python
resp = billing.get_subscription(uid)
print(resp)                 # see the ACTUAL value once:
# {'data': {'plan_id': 'pro', 'status': 'active'}}
save_plan(uid, resp["data"]["plan_id"])
```

One `print` of the real value beats an hour of reasoning about what the API "should" return. The same rule applies to "is this safe?" / "does this work?" — show the observed value, don't assert it. Nothing in the stack is magic; go look.

---

## Anti-pattern summary

| Principle | Anti-pattern | The move |
|-----------|--------------|----------|
| Complexity is the enemy | New manager/wrapper/strategy to do one thing | Least machinery that works; extract only on the 2nd real caller |
| You have never refactored enough | Same fact in N places + a reconciler | Collapse to one source of truth; delete the glue |
| Wide interfaces | 6-arg function / options bag | Fix the boundary — split concerns or pass one value |
| Understand the stack | Assume the API/return shape; assert "works" | Print the real value; read the callsites first |

## Key insight

The complex versions follow real design patterns — they just apply them **before they're needed**. The cost is always timing: complexity added early makes code harder to read, hides more bugs, and is more to maintain. George Hotz's reflex inverts the default question. It is never "what do I add?" but **"what can I remove?"** A negative diff that keeps the behavior is the best result you can get.
