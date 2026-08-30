# Deploying `non_profit` to the GCP ERPNext instance (frappe_docker)

Runbook for shipping the v16-compatibility fixes (branch
`fix/erpnext-v16-compatibility`) to the running frappe_docker-based ERPNext
instance on GCP. Written from local machine + GCP CLI access; nothing here
runs automatically.

## 0. Prerequisites

- Valid GitHub auth for pushing to `origin` (this repo's fork,
  `https://github.com/badaiaqrandista/non_profit`). Check with:
  ```bash
  gh auth status
  ```
  If invalid: `gh auth login -h github.com`.
- `gcloud` authenticated against the target GCP project, and
  `docker`/`kubectl` configured for that project as applicable.
- A checkout of `frappe_docker` (https://github.com/frappe/frappe_docker) to
  build the custom image from.

## 1. Push the branch (or merge and push `develop`)

```bash
cd /Users/badaiaqrandista/Sources/frappe/non_profit
git push -u origin develop
git push -u origin fix/erpnext-v16-compatibility
```

Merge `fix/erpnext-v16-compatibility` into whichever branch production's
`apps.json` tracks before building, or point `apps.json` (step 2) directly
at the fix branch/commit for a first test.

## 2. Point `apps.json` at this fork/branch

In your `frappe_docker` checkout, edit (or create) `apps.json`:

```json
[
  {"url": "https://github.com/frappe/frappe", "branch": "version-16"},
  {"url": "https://github.com/frappe/erpnext", "branch": "version-16"},
  {"url": "https://github.com/badaiaqrandista/non_profit", "branch": "develop"}
]
```

Use the exact branch/commit you want deployed. Pin to a commit SHA instead
of a branch name for anything you want to be reproducible.

## 3. Build the custom image

```bash
cd frappe_docker
export APPS_JSON_BASE64=$(base64 -w0 apps.json)

docker build \
  --build-arg=FRAPPE_PATH=https://github.com/frappe/frappe \
  --build-arg=FRAPPE_BRANCH=version-16 \
  --build-arg=APPS_JSON_BASE64=$APPS_JSON_BASE64 \
  -t <region>-docker.pkg.dev/<gcp-project>/<repo>/erpnext-non-profit:<tag> \
  -f images/custom/Containerfile .
```

Replace `<region>`, `<gcp-project>`, `<repo>`, `<tag>` (e.g. a date or git
short SHA) with real values.

## 4. Push the image to Artifact Registry

```bash
gcloud auth configure-docker <region>-docker.pkg.dev
docker push <region>-docker.pkg.dev/<gcp-project>/<repo>/erpnext-non-profit:<tag>
```

## 5. Back up the site before rolling out

```bash
docker compose exec backend bench --site <site-name> backup --with-files
```

(Copy the backup off the container/host before proceeding, per your normal
backup-retention process.)

## 6. Roll out the new image

**Single VM / docker compose:**
1. Update the image reference in `compose.yaml` (or the env var it reads,
   e.g. `CUSTOM_IMAGE` / `CUSTOM_TAG`) to the tag pushed in step 4.
2. ```bash
   docker compose pull
   docker compose up -d
   ```

**GKE:**
```bash
kubectl set image deployment/<backend-deployment> backend=<new-image> -n <namespace>
# repeat for worker/scheduler/websocket deployments using the same image
```
or update the Helm values / manifest and `kubectl apply -f ...`.

## 7. Migrate and clear cache

```bash
docker compose exec backend bench --site <site-name> migrate
docker compose exec backend bench --site <site-name> clear-cache
```

(On GKE, run these via `kubectl exec` into the backend pod instead.)

## 8. Verify

- Check container/pod logs for errors on startup.
- Confirm `non_profit` app is listed: `bench --site <site-name> list-apps`.
- Exercise the fixed path: create a `Donation`, run it through
  `on_payment_authorized` / the payment entry flow, confirm the `Payment
  Entry` submits without the old `get_account_currency` import error or the
  tuple-unpacking bug.
- Confirm app install/reinstall no longer crashes on the removed
  Domain/Domain Settings call (only relevant if reinstalling `non_profit`
  on a fresh site).

## Rollback

If something breaks: revert `compose.yaml` / the k8s manifest to the
previous image tag, `docker compose up -d` (or re-apply the prior
manifest), then restore the pre-migration backup from step 5 if a
migration already ran and needs undoing.
