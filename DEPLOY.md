# Deploying blancopop — serverless on AWS

Fully serverless: **AWS Amplify Hosting** (Next.js SSR on Lambda + CloudFront),
**Aurora PostgreSQL** for data, **S3** for media. The app picks Postgres + S3
automatically when the env vars are set (SQLite + local disk otherwise), so the
same codebase runs locally and serverless with no branches.

---

## 1. One-time AWS setup

**S3 bucket** for media:
```bash
aws s3 mb s3://blancopop-media
# allow public read of objects (the site serves images directly), or front with CloudFront
```

**Aurora PostgreSQL** — you already have the cluster. Create a database:
```sql
CREATE DATABASE blancopop;
```
Make sure the cluster is reachable from Amplify's compute (same VPC, or a
public endpoint with a security group that allows it). Note the connection
string: `postgres://USER:PASSWORD@HOST:5432/blancopop`.

## 2. Connect Amplify to the repo
- Amplify console → **New app → Host web app** → GitHub → pick `nephilim93/blancopop`.
- Amplify auto-detects [`amplify.yml`](amplify.yml) (appRoot `cms`, build = `next build`).
- It provisions Lambda SSR + CloudFront automatically.

## 3. Set environment variables (Amplify → App settings → Environment)
| Key | Value |
|-----|-------|
| `PAYLOAD_SECRET` | a long random string (`openssl rand -hex 32`) |
| `DATABASE_URI` | `postgres://USER:PASSWORD@HOST:5432/blancopop` |
| `S3_BUCKET` | `blancopop-media` |
| `S3_REGION` | e.g. `us-east-1` |

Give the Amplify compute role **S3 read/write** on the bucket (then no keys are
needed in env). For local testing against S3 you can instead set
`S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY`.

## 4. First deploy
Push to `main` (or click **Run build**). On first boot Payload **creates the
Postgres schema automatically** in Aurora. When the build is green, open
`https://<app>.amplifyapp.com/admin` and **create the first admin user**.

## 5. Load the content into Aurora + S3
The data isn't in git (DB is regenerable). Migrate it from the exported
snapshot, uploading the recovered images from the repo's `media/` folder
straight to S3 — no proxy, no Wayback re-fetch. From a machine with the repo:

```bash
cd scraper
PAYLOAD_API=https://<app>.amplifyapp.com/api \
PAYLOAD_EMAIL=admin@blancopop.com PAYLOAD_PASSWORD=<your-admin-pw> \
python3 migrate_serverless.py
```
This seeds the 8 categories, uploads ~2,267 images to S3, then creates all
575 posts + pages + galleries with their categories and images wired.
(`migration_data.json`, committed in the repo, is the content snapshot.)

## 6. Domain + HTTPS
Amplify → **Domain management** → add `blancopop.com`. Amplify issues the TLS
cert and wires CloudFront. Done.

## Updating later
Push to `main` → Amplify rebuilds and redeploys automatically.

---

## Notes
- **No servers to manage** — Lambda scales to zero, Aurora is your existing
  cluster, S3 holds media. This is the serverless shape you asked for.
- **Schema migrations**: Payload pushes schema changes on deploy in dev mode.
  For controlled prod migrations, run `npm run payload migrate` against Aurora
  (see Payload docs) — only needed when you change collection fields.
- **Local dev still works unchanged**: with no `DATABASE_URI`/`S3_BUCKET`, it
  uses SQLite + `./media`, exactly as before.
