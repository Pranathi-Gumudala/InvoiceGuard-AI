# Deployment status
Local server started successfully and frontend build passed. GitHub CLI authentication check returned "You are not logged into any GitHub hosts." The available GitHub connector did not expose repository creation. No remote repository or deployment URL is claimed. A request to the Render dashboard reached the service (HTTP 200) but publishing requires an authenticated hosting account and a remote repository. No real council data should be used in free hosting.

## Publish yourself (after code review)
1. Create a new empty GitHub repository (private while reviewing).
2. From this project directory: `git init`, `git add .`, `git commit -m "InvoiceGuard prototype"`, `git branch -M main`, `git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git`, `git push -u origin main`. If already initialized, omit init/commit until needed.
3. Open Render dashboard; use New Blueprint, connect repository, and select render.yaml. Supply a Gemini API key if using Gemini. Confirm current free plan eligibility and data policies before creating the service.
4. Once build succeeds, visit the service URL and check /api/health, upload a synthetic fixture, verify approval/export, and document the verified URL.
5. Free service filesystem may be ephemeral. Duplicate and audit records can disappear on redeploy; this is a blocker for real use. Use only synthetic files and authenticated/private access.
