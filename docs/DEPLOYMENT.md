# Deployment

The CLI is a single-process batch job, with one Chromium subprocess and
independent browser contexts. It requires outbound HTTPS and a trusted model
endpoint, and writes a single JSON report.

## Docker

The image installs the matching Chromium headless shell and system dependencies,
preloads the default tokenizer, and runs as UID 10001. Use the Playwright
container seccomp profile to permit sandbox user namespaces:

```sh
docker build -t lead-enrichment-agent .
curl -fsSLo /tmp/lead-enrichment-seccomp.json \
  https://raw.githubusercontent.com/microsoft/playwright/v1.58.0/utils/docker/seccomp_profile.json
mkdir -p container-output
# On Linux, run: sudo chown 10001:10001 container-output
docker run --rm --init --shm-size=512m \
  --security-opt seccomp=/tmp/lead-enrichment-seccomp.json \
  --env-file .env \
  -v "$PWD/container-output:/app/outputs" \
  lead-enrichment-agent postman.com supabase.com vapi.ai
```

For Docker Desktop with a host-local model, set
`LLM_BASE_URL=http://host.docker.internal:8080/v1` for the container and expose
the model on an address reachable from Docker. Change the base URL to an HTTPS
endpoint for production. Docker's `--env-file` accepts the included `.env.example`
after copying to `.env`; process environment takes precedence over the file the
local CLI loads.

Configure production egress to deny private ranges, cloud metadata and other
internal destinations in addition to the application proxy. Preserve network
access for public DNS/HTTPS and the specific model endpoint. Set `CONCURRENCY=1`
on memory-constrained runners. Use separate output paths for concurrent batch
jobs so one completed report does not overwrite another.

The crawl is intentionally limited to first-party HTTPS documents. Browser
filtering drops media, WebSockets, third-party resources and mutating requests.
Page redirects are constrained by the CONNECT proxy; Playwright route hooks only
see the first request of an HTTP redirect chain, so the final page's robots policy
is also checked before using its content. A same-site redirect may reach its
destination before this final robots check. No bot challenge is solved or bypassed.
