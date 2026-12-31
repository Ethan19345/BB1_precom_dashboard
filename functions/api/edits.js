/* Shared store of the dashboard edits (comments, revised dates), user 31-Dec-26: a comment saved on one device shows on every device.
   The browser encrypts every edit (AES-GCM) before sending it: this function and the database only hold ciphertext.
   GET  ?since=<seq>  read token   -> rows changed after seq
   POST {rows:[{id,at,ct}]}  write token (in the page only after the Master key) -> the newest "at" per id wins; every version is kept in "log".
   env: DB = D1 database, RH / WH = SHA-256 of the read / write token (random 256-bit keys). */
const ORI = ['https://ethan19345.github.io', 'https://bb1ptscmc-precom.pages.dev'];
const head = r => { const o = r.headers.get('Origin') || ''; return { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', 'Vary': 'Origin', 'Access-Control-Allow-Origin': ORI.includes(o) ? o : ORI[1], 'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Max-Age': '86400' } };
const out = (r, b, s = 200) => new Response(JSON.stringify(b), { status: s, headers: head(r) });
async function may(r, want) {
  const t = (r.headers.get('Authorization') || '').replace(/^Bearer /, ''); if (!t || !want) return false;
  const h = [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)))].map(b => b.toString(16).padStart(2, '0')).join('');
  let d = h.length ^ want.length; for (let i = 0; i < h.length; i++) d |= h.charCodeAt(i) ^ want.charCodeAt(i); return d === 0;
}
let ready = false;
async function init(db) {
  if (ready) return;
  await db.batch([
    db.prepare('CREATE TABLE IF NOT EXISTS edits(id TEXT PRIMARY KEY, at TEXT NOT NULL, ct TEXT NOT NULL, seq INTEGER NOT NULL)'),
    db.prepare('CREATE INDEX IF NOT EXISTS edits_seq ON edits(seq)'),
    db.prepare('CREATE TABLE IF NOT EXISTS log(n INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT, at TEXT, ct TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP)')]);
  ready = true;
}
export const onRequestOptions = ({ request }) => new Response(null, { status: 204, headers: head(request) });
export async function onRequestGet({ request, env }) {
  try {
    if (!env.DB) return out(request, { error: 'no database' }, 503);
    if (!await may(request, env.RH)) return out(request, { error: 'not allowed' }, 401);
    await init(env.DB);
    const s = Math.max(0, parseInt(new URL(request.url).searchParams.get('since') || '0', 10) || 0);
    const q = await env.DB.prepare('SELECT id, at, ct, seq FROM edits WHERE seq > ?1 ORDER BY seq').bind(s).all();
    return out(request, { rows: q.results, seq: q.results.length ? q.results[q.results.length - 1].seq : s });
  } catch (e) { return out(request, { error: 'store error' }, 500); }
}
export async function onRequestPost({ request, env }) {
  try {
    if (!env.DB) return out(request, { error: 'no database' }, 503);
    if (!await may(request, env.WH)) return out(request, { error: 'not allowed' }, 401);
    const t = await request.text(); if (t.length > 900000) return out(request, { error: 'too large' }, 413);
    const R = JSON.parse(t).rows;
    if (!Array.isArray(R) || !R.length || R.some(x => !/^[0-9a-f]{64}$/.test(x.id) || !/^\d{4}-\d\d-\d\dT[\d:.]+Z$/.test(x.at) || typeof x.ct !== 'string')) return out(request, { error: 'bad request' }, 400);
    await init(env.DB); const j = JSON.stringify(R);
    await env.DB.batch([
      env.DB.prepare("INSERT INTO edits(id, at, ct, seq) SELECT json_extract(value,'$.id'), json_extract(value,'$.at'), json_extract(value,'$.ct'), (SELECT COALESCE(MAX(seq),0)+1 FROM edits) FROM json_each(?1) WHERE true ON CONFLICT(id) DO UPDATE SET at=excluded.at, ct=excluded.ct, seq=excluded.seq WHERE excluded.at > edits.at").bind(j),
      env.DB.prepare("INSERT INTO log(id, at, ct) SELECT json_extract(value,'$.id'), json_extract(value,'$.at'), json_extract(value,'$.ct') FROM json_each(?1)").bind(j)]);
    return out(request, { ok: R.length });
  } catch (e) { return out(request, { error: 'store error' }, 500); }
}
