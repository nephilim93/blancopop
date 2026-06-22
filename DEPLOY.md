# Deploying blancopop to AWS

This app is **Payload v3 + Next.js 15** with a **SQLite** database and media
files on local disk. That means: one instance with persistent storage. Don't
use Lambda/serverless — the filesystem is ephemeral there and SQLite + uploads
need a real disk. A single **EC2** (or **Lightsail**, simpler/cheaper) instance
is the right fit.

Requirements: Node 20+, ~2 GB RAM (1 GB works for low traffic), ~2 GB disk.

---

## 1. Provision the instance
- Launch **EC2 Ubuntu 22.04** (t3.small) or a **Lightsail** $5–10 plan.
- Security group / firewall: open **22** (SSH), **80** (HTTP), **443** (HTTPS).
- SSH in: `ssh ubuntu@<server-ip>`

## 2. Install Node + tooling
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt-get install -y nodejs git nginx
sudo npm install -g pm2          # keeps the app running + restarts on reboot
```

## 3. Get the code
```bash
git clone git@github.com:nephilim93/blancopop.git
cd blancopop/cms
npm install
```
(The recovered **media images are in the repo**, so they arrive with the clone.)

## 4. Create the env file
```bash
cp .env.example .env
nano .env
```
Set a strong `PAYLOAD_SECRET` (e.g. `openssl rand -hex 32`). Leave
`DATABASE_URL=file:./blancopop.db`. The `PROXY_*` vars are only needed if you
re-run the scraper — not for serving the site, so they can stay as placeholders.

## 5. Get the database
The SQLite DB is **not** in git (it's regenerable). Two options:

**A — copy the working DB up (fastest).** From *this* machine:
```bash
scp /home/nephilim93/web/blancopop/cms/blancopop.db ubuntu@<server-ip>:~/blancopop/cms/blancopop.db
```

**B — rebuild it on the server from the committed scrape:**
```bash
# create schema + admin user
npm run build && npm start &     # first boot creates blancopop.db
# open http://<server-ip>:3000/admin once to create the first admin user, then:
cd ../scraper && python3 import_text.py && python3 assign_categories.py
```
Use **A** unless you want a fresh import. Media records already point at the
files in `media/`, so A "just works".

## 6. Build + run
```bash
cd ~/blancopop/cms
npm run build
pm2 start "npm run start" --name blancopop
pm2 save && pm2 startup     # run the command it prints, so it survives reboot
```
App now listens on `http://<server-ip>:3000`.

## 7. Put nginx in front (port 80 → 3000)
```bash
sudo tee /etc/nginx/sites-available/blancopop >/dev/null <<'NGINX'
server {
  listen 80;
  server_name blancopop.com www.blancopop.com;   # or the server IP
  client_max_body_size 25M;                       # media uploads
  location / {
    proxy_pass http://127.0.0.1:3000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }
}
NGINX
sudo ln -s /etc/nginx/sites-available/blancopop /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

## 8. Domain + HTTPS
- Point the domain's **A record** at the server IP.
- Free TLS:
```bash
sudo snap install --classic certbot
sudo certbot --nginx -d blancopop.com -d www.blancopop.com
```

## Updating later
```bash
cd ~/blancopop && git pull
cd cms && npm install && npm run build && pm2 restart blancopop
```

---

## Backups (do this)
The whole site is two things: `cms/blancopop.db` and `media/`. Back them up:
```bash
# nightly cron, for example
tar czf ~/blancopop-backup-$(date +%F).tgz ~/blancopop/cms/blancopop.db ~/blancopop/media
# then copy to S3:  aws s3 cp ~/blancopop-backup-*.tgz s3://your-bucket/
```

## When to outgrow this (not now)
SQLite + local disk is fine for this content site on one box. Only if you need
multiple app servers or zero-downtime scaling:
- Move the DB to **Postgres/RDS** (Payload supports it — swap the db adapter).
- Move media to **S3** (`@payloadcms/storage-s3`).
Until then, the single instance is simpler and cheaper.
