# MuleNet: Mule Account Network Detector

Connects cybercrime complaints that mention the same UPI ID, phone number or bank
account, and shows the evidence behind every link.

**Live demo:** https://mulenet-eta.vercel.app
(server: https://mulenet-api-fgpt.onrender.com, which can take a minute to wake up)

The main question it tries to answer: **can complaints be connected without wrongly
linking unrelated people?**

All demo data is fake. This is a learning prototype, not an investigation tool.
A link is a lead to check, not proof that anyone is guilty.

## Check a message

For one person rather than an investigator. Paste a suspicious message or describe what
happened, and get a risk level (high, medium or no clear warning signs), the words that
raised it, the likely kind of scam, any match with the known complaints, and what to do next.

It uses hand-written rules in `mulenet/check.py`, not a trained model. It reads English and
some Hinglish, not Hindi script. New or unusually worded scams can slip through, and some
genuine messages may be flagged, including warnings that describe a scam. The complaint match runs against the fake demo data only.

## Run it locally

```bash
pip install -r requirements.txt
python server.py                     # website and API on http://127.0.0.1:8000
```

## Deploy

Push this folder to a GitHub repository first.

**1. Server on Render**

1. In Render choose **New > Blueprint** and pick the repository. `render.yaml` has the settings.
2. Wait for the deploy, then copy the address, for example `https://mulenet-api.onrender.com`.
   Opening it should show the website. `/api/health` should show `{"ok":true}`.

**2. Website on Vercel**

1. Put the Render address in `web/config.js`, with no slash at the end. Commit and push.
2. In Vercel choose **Add New > Project** and pick the repository.
3. Set **Root Directory** to `web`, set the framework to **Other**, and deploy.

A free Render service sleeps after 15 minutes without visitors and takes about a minute
to wake. Open the site a few minutes before showing it to anyone.

By default any website may call the API. To limit it, set `ALLOWED_ORIGINS` on Render to
your Vercel address.

## Tests and accuracy

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests
python -m mulenet.evaluate           # accuracy table
streamlit run app.py                 # the earlier, simpler dashboard
```

To use your own complaints, paste them in **Try your data**, or upload a CSV with a
`text` column (`id`, `date` and `state` are optional). Use fake or anonymised text only:
it is sent to the server, and there is no login.

## How it works

| Step | File | What it does |
|---|---|---|
| Make data | `mulenet/generate.py` | English and Hinglish complaints with 4 hidden rings, typos and genuine shared numbers |
| Extract | `mulenet/extract.py` | Finds UPI IDs, phones, accounts and amounts with pattern matching |
| Link | `mulenet/link.py` | Builds a graph with NetworkX and finds connected groups |
| Measure | `mulenet/evaluate.py` | Compares the groups with the hidden truth |
| Serve | `server.py` | FastAPI: the JSON API, and the website when run locally or on Render |
| Show | `web/` | The website, in plain HTML, CSS and JavaScript with no build step |

Three safeguards against false links:

1. A victim's own number and a bank's official helpline are not linked on.
2. An item seen in 6 or more complaints is held for review if, without it, fewer than
   half of those complaints stay connected to each other (a shop, for example).
3. A reviewer can mark any item as genuine, or approve a held one.

## Results

Average over 20 generated datasets of 200 complaints. The holding rule was tuned on
different datasets (numbers 101-120).

| Setup | Links correct | Links found | Unrelated complaints pulled in |
|---|---|---|---|
| Link everything | 18.8% | 97.1% | 29.7 |
| Skip own and helpline numbers | 32.2% | 96.4% | 15.8 |
| **Also hold common items (default)** | **96.9%** | **93.6%** | **3.5** |
| Default + Louvain communities | 98.7% | 76.5% | 3.5 |

A "link" is a pair of complaints placed in the same group.

Louvain community detection made few extra gains and broke up real rings, so it is
off by default.

**These numbers do not show real-world accuracy.** The same project wrote both the
fake complaints and the rules that read them.

## Demo script

1. **Home:** click **Connect the dots**. 200 complaints move into 5 linked groups.
2. **Investigate:** follow the four **Guided demo** buttons:
   the ring behind 37 complaints, the evidence, the held shop UPI ID, and a false link
   (three unrelated victims mention one delivery person) that you remove by hand.
3. **Accuracy:** show what the safeguards change.
4. **Try your data:** fill in the example and connect it.

## Limitations

- Misses masked accounts (`XXXXXX1234`), numbers written in words, and Hindi script.
- A single mistyped digit breaks a link.
- A genuine item shared by fewer than 6 complaints still causes a false link.
- A mule ID that is the only clue in 6 or more complaints is held, and needs a
  reviewer to approve it.
- Complaints usually name only the first account. Following money further needs bank
  transaction data.
- There is no login or audit trail, and reviewer decisions are lost when the page reloads.

## Ideas for next steps

- Ask other people to write test complaints, then measure extraction on those.
- Suggest near-matches (one digit different) for a reviewer to confirm.
- Add transaction records to trace money beyond the first account.
