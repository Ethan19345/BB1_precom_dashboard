/* BB1 dashboard - comments backup (Google Apps Script of the Google Sheet with the same name).
   Every "Save edits" in the dashboard adds one line to "Backups" and one line per comment / date to "Edits". Nothing is ever overwritten.
   Deploy: Deploy > New deployment > Web app > Execute as: Me > Who has access: Anyone. The dashboard proves itself with its own keys. */
var TZ = 'Asia/Bangkok';
var HB = ['Backup time', 'Saved by', 'Items', 'Backup no.', 'Time (UTC)'];
var HE = ['Backup time', 'Saved by', 'Type', 'Subsystem', 'Discipline', 'FTP', 'Tag', 'Value', 'Edited at', 'Edit ID', 'Backup no.', 'Data', 'Data 2', 'Data 3', 'Data 4'];
var CUT = 45000; // a cell holds 50,000 characters

function doGet() { return out_({ ok: true, app: 'BB1 comments backup' }); }

function doPost(e) {
  try {
    var q = JSON.parse(e.postData.contents), P = PropertiesService.getScriptProperties();
    if (q.op === 'init') { // the first call links this sheet to the dashboard, later calls must bring the same keys
      if (!P.getProperty('RH')) { P.setProperties({ RH: String(q.RH), WH: String(q.WH) }); sheets_(); }
      return out_({ ok: P.getProperty('RH') === q.RH && P.getProperty('WH') === q.WH, last: last_() });
    }
    if (q.op === 'save') {
      if (!P.getProperty('WH') || hash_(q.w) !== P.getProperty('WH')) return out_({ error: 'not allowed' });
      return out_(save_(q));
    }
    if (!P.getProperty('RH') || hash_(q.r) !== P.getProperty('RH')) return out_({ error: 'not allowed' });
    if (q.op === 'last') return out_({ ok: true, last: last_() });
    if (q.op === 'load') return out_(load_());
    return out_({ error: 'unknown request' });
  } catch (x) { return out_({ error: 'the sheet could not be read or written' }); }
}

function save_(q) {
  var E = q.edits; if (!Array.isArray(E) || !E.length || E.length > 5000) return { error: 'nothing to save' };
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try { // somebody saved after this page had loaded: the page loads again, merges and then saves (two people at the same moment)
    var S = sheets_(); if (q.base != null && S.b.getLastRow() - 1 !== Number(q.base)) return { ok: true, changed: true, last: last_() };
    var now = new Date(), t = Utilities.formatDate(now, TZ, 'dd-MMM-yyyy HH:mm:ss'), no = S.b.getLastRow(), by = txt_(q.by);
    var rows = E.map(function (e) {
      var j = JSON.stringify(e), d = []; for (var i = 0; i < 4; i++) d.push(j.substr(i * CUT, CUT));
      if (j.length > 4 * CUT) throw new Error('too long');
      var v = typeof e.value === 'string' ? e.value : JSON.stringify(e.value);
      return [t, txt_(e.by || q.by), txt_(e.type), txt_(e.sub), txt_(e.disc), txt_(e.ftp), txt_(e.tag), txt_(v.substr(0, CUT)),
        Utilities.formatDate(new Date(e.at), TZ, 'dd-MMM-yyyy HH:mm:ss'), txt_(e.id), no].concat(d.map(txt_));
    });
    room_(S.e, rows.length); room_(S.b, 1);
    S.e.getRange(S.e.getLastRow() + 1, 1, rows.length, HE.length).setValues(rows);
    S.b.getRange(S.b.getLastRow() + 1, 1, 1, HB.length).setValues([[t, by, rows.length, no, txt_(now.toISOString())]]);
    SpreadsheetApp.flush();
    return { ok: true, last: last_() };
  } finally { lock.releaseLock(); }
}

function load_() { // the newest version of every edit
  var L = last_(), S = sheets_(), n = S.e.getLastRow() - 1, m = {}; // the time first: a batch written meanwhile is then seen as new
  if (n > 0) S.e.getRange(2, 12, n, 4).getValues().forEach(function (r) {
    try { var e = JSON.parse(r.join('')); if (!m[e.id] || String(e.at) >= String(m[e.id].at)) m[e.id] = e; } catch (x) { }
  });
  return { ok: true, rows: Object.keys(m).map(function (k) { return m[k]; }), last: L };
}

function last_() {
  var b = sheets_().b, n = b.getLastRow(); if (n < 2) return null;
  var r = b.getRange(n, 1, 1, HB.length).getValues()[0];
  return { by: String(r[1]), n: Number(r[2]), no: Number(r[3]), at: r[4] instanceof Date ? r[4].toISOString() : String(r[4]) };
}

function sheets_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  function get(name, head) {
    var s = ss.getSheetByName(name); if (s) return s;
    s = ss.insertSheet(name); s.getRange(1, 1, 1, head.length).setValues([head]).setFontWeight('bold').setBackground('#3e4b5e').setFontColor('#ffffff'); s.setFrozenRows(1);
    s.getRange(1, 1, s.getMaxRows(), head.length).createFilter(); return s;
  }
  var r = { b: get('Backups', HB), e: get('Edits', HE) }; return r;
}
function room_(s, n) { var m = s.getLastRow() + n - s.getMaxRows(); if (m > 0) s.insertRowsAfter(s.getMaxRows(), m + 200); }
function txt_(v) { v = v == null ? '' : String(v); return v ? "'" + v : ''; } // always text, never a formula or a date
function hash_(s) { return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, String(s)).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join(''); }
function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
