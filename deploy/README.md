# Deploy the SceneNav AI private beta

The Compose stack runs a single FastAPI worker on a private container network. Caddy terminates HTTPS and authenticates invited users. Keep the API port private. The API trusts the user identity that Caddy injects after authentication.

## If the frontend is already on Vercel

Redeploy the frontend from the release branch to remove simulated matching. In the Vercel project use the `frontend` root directory, the Vite preset, and Node.js 24. The Vercel static deployment can continue serving the research showcase. Use a separate hostname such as `beta.example.com` for the Compose stack so signed-in users reach the frontend and the API through the same HTTPS origin and the same access gateway.

## First deployment

1. Use a Linux host with Docker Compose v2, at least 4 GB RAM, and persistent storage. Point your DNS name at the host and allow inbound TCP 80 and 443.
2. Copy and edit the deployment environment from the repository root.

   ```sh
   cp deploy/beta.env.example deploy/beta.env
   ```

   Set `SCENAV_SITE` to your domain and `SCENAV_ORIGIN` to the same browser origin, including `https://` and any explicit port. Keep this file on the host.

3. Generate a distinct password for each invitee. Enter it interactively at the Caddy prompt.

   ```sh
   docker run --rm -it caddy:2.10-alpine caddy hash-password
   ```

   Put one username and bcrypt hash per line in `deploy/accounts.caddy`, for example `alice <bcrypt-hash>`. Keep the file private. Add or revoke access by updating the account file and running `docker compose --env-file deploy/beta.env up -d --force-recreate gateway`.

   ```sh
   docker compose --env-file deploy/beta.env up -d --build --wait
   ```

4. Verify that anonymous requests receive HTTP 401. Sign in with two distinct accounts. Submit a sample match, download the PDF, and confirm that copying the job URL to the second account returns HTTP 404. Restart the API and retrieve the same job again using the account that created it.

## Operations

- Uploads are capped at 12 MB per image and 4,500 pixels per side. The default capacity is two concurrent matches and six attempts per account per minute. Run staging load checks with imagery representative of your users before raising these limits.
- Job metadata and generated visualizations live on the `jobs` volume. Jobs expire after 24 hours by default. The cleanup task allows an additional hour before deleting expired files from disk. Include the volume in disk monitoring and backup policies. Avoid logging credentials or publishing job data. Use unique usernames and wait for their old jobs to expire before reassigning an account name.
- Watch for increases in 5xx responses, match latency, memory use, and disk utilization. Inspect service status with `docker compose --env-file deploy/beta.env ps` and errors with `docker compose --env-file deploy/beta.env logs --since 30m`.
- To roll back, check out the last deployed revision and run the same Compose command. Keep the project name and volumes stable across releases. Back up persistent data before changing its layout.
- Use this deployment for invited image-matching users. Validate localization performance and false-match rates with independent field data before any safety-critical navigation use. A multi-host rollout needs external identity, shared job and artifact storage, and distributed limits.
