const test = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { MockAgent, getGlobalDispatcher, setGlobalDispatcher } = require("undici");

const ROOT = path.join(__dirname, "..");
const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "manifest.json"), "utf8"));
const cli = path.join(ROOT, "node_modules/@anthropic-ai/mcpb/dist/cli/cli.js");

test("MCPB validates the UV manifest and rejects invalid schemas under Zod 4", (t) => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "mcpb-zod-"));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  fs.copyFileSync(path.join(ROOT, "icon.png"), path.join(directory, "icon.png"));
  const file = path.join(directory, "manifest.json");
  function validate(value) {
    fs.writeFileSync(file, JSON.stringify(value));
    const result = spawnSync(process.execPath, [cli, "validate", file], {
      encoding: "utf8", timeout: 10000,
    });
    assert.ifError(result.error);
    assert.equal(result.signal, null);
    return result;
  }
  const good = validate(manifest);
  assert.equal(good.status, 0, good.stdout + good.stderr);
  for (const mutate of [
    (m) => { m.server.mcp_config.env.CATALYST_EDGE_TRANSPORT = 42; },
    (m) => { m.server.type = "invalid"; },
    (m) => { m.user_config.sec_user_agent.required = "true"; },
    (m) => { m.tools = [{ name: 42 }]; },
    (m) => { m.unexpected = "not a manifest field"; },
  ]) {
    const invalid = structuredClone(manifest);
    mutate(invalid);
    const result = validate(invalid);
    assert.notEqual(result.status, 0, result.stdout + result.stderr);
    assert.match(result.stdout + result.stderr, /Manifest validation failed/i);
  }
});

test("Blob uses the overridden OIDC client and forwards only synthetic credentials", async (t) => {
  // The token is deliberately unsigned/synthetic; the SDK forwards it to a mock,
  // not to Vercel. No real secret, store, or network connection is used.
  const segment = (v) => Buffer.from(JSON.stringify(v)).toString("base64url");
  const token = `${segment({ alg: "RS256" })}.${segment({
    exp: Math.floor(Date.now() / 1000) + 3600,
  })}.c2ln`;
  const origin = "https://blob-regression.invalid";
  const vars = {
    VERCEL_BLOB_API_URL: origin,
    VERCEL_OIDC_TOKEN: token,
    BLOB_STORE_ID: "store_test",
    VERCEL_OIDC_TOKEN_FILE: undefined,
    BLOB_READ_WRITE_TOKEN: undefined,
  };
  const originals = new Map(Object.keys(vars).map((k) => [k, process.env[k]]));
  for (const [key, value] of Object.entries(vars)) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
  const previous = getGlobalDispatcher();
  const agent = new MockAgent();
  agent.disableNetConnect();
  setGlobalDispatcher(agent);
  t.after(async () => {
    setGlobalDispatcher(previous);
    await agent.close();
    for (const [key, value] of originals) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });

  const pathname = "regression.json";
  agent.get(origin).intercept({
    path: "/?url=regression.json",
    method: "GET",
    headers: {
      authorization: `Bearer ${token}`,
      "x-vercel-blob-store-id": "test",
    },
  }).reply(200, { pathname, uploadedAt: "2026-12-17T00:00:00Z" }, {
    headers: { "content-type": "application/json" },
  });

  const { head } = require("@vercel/blob");
  const result = await head(pathname);
  assert.equal(result.pathname, pathname);
  agent.assertNoPendingInterceptors();
});
