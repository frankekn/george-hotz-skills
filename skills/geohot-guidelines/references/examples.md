# Refactoring & Simplification Examples

Concrete before/after calls for **Mode B**. The complex versions are not syntactically wrong — they add machinery before a second real caller or invariant earns it.

---

## 1. Single-caller abstraction

**Request:** "Add retry to `fetch`."

**Over-layered (1 caller, 2 new classes):**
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
    ...
```

**Same capability, zero new layers:**
```python
def fetch(url):
  for i in range(3):
    try:
      return _get(url)
    except TransientError:
      if i == 2:
        raise
      time.sleep(2 ** i)
```

**Rule:** Keep the existing `fetch(url)` surface until a second real caller needs a different retry policy.

---

## 2. Duplicated truth + reconciler (preserving invariants)

**Three copies + dispatcher:**
```python
def price_with_tax_us(p): return round(p * 1.07, 2)
def price_with_tax_eu(p): return round(p * 1.20, 2)
def price_with_tax_jp(p): return round(p * 1.10, 2)

def price_with_tax(p, region):
  if region == "us": return price_with_tax_us(p)
  if region == "eu": return price_with_tax_eu(p)
  if region == "jp": return price_with_tax_jp(p)
  raise ValueError(region)
```

**Collapsed to one source of truth (exact `ValueError` invariant kept):**
```python
TAX = {"us": 0.07, "eu": 0.20, "jp": 0.10}

def price_with_tax(p, region):
  if region not in TAX:
    raise ValueError(region)
  return round(p * (1 + TAX[region]), 2)
```

**Rule:** Delete the reconciler and redundant helpers only after checking callers with `rg`, and preserve the original error type (`ValueError`, not an accidental `KeyError`).

---

## 3. Wide interface vs. options bag

**Wide boundary mixing two concerns (*what* to send + *how* to deliver):**
```python
def send_email(to, subject, body, cc, bcc, reply_to, html, attachments, priority, retries):
  ...
```

**Bad fix (hiding width behind an untyped bag):**
```python
def send_email(to, **options):  # hides 9 parameters, breaks static checks
  ...
```

**Real boundary fix (pass the domain value the caller already holds, keep delivery separate):**
```python
def send(email: Email, *, retries: int = 3):
  ...
```

**Rule:** Distinguish a genuine domain object (`Email` used across callers) from a one-off options bag invented solely to shrink an argument list. If no shared domain value exists, split the function along responsibility lines instead.

---

## 4. Observe first, then lock the contract

**Guessing the response shape:**
```python
resp = billing.get_subscription(uid)
save_plan(uid, resp["plan"]["name"])  # KeyError in prod
```

**Inspect the real payload, then codify it in a test:**
```python
# Observed from live/recorded response:
# {"data": {"plan_id": "pro", "status": "active"}}
resp = billing.get_subscription(uid)
save_plan(uid, resp["data"]["plan_id"])
```

**Rule:** Print or query the real payload once (or read the schema/fixture), verify with a runnable test against that recorded shape, and remove temporary debug prints before finishing.
