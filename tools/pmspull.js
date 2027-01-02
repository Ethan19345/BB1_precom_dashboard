function __bb1PmsPull(dry,mod){mod=mod==='LQP'?'LQP':'CPP';const M={CPP:{fac:'CPP TOPSIDE',ok:s=>typeof s==='string'&&s.startsWith('CPPT-')&&!s.startsWith('CPPT-00'),file:'BB1 PMS live'},LQP:{fac:'LQ TOPSIDE,LQ MODULE,LQ UTILITY',ok:s=>typeof s==='string'&&/^CLQ[MU]-/.test(s)&&!/^CLQ[MU]-00/.test(s),file:'BB1 LQP PMS live'}}[mod];return (async()=>{
 const say=t=>{let d=document.getElementById('__bb1p');if(!d){d=document.createElement('div');d.id='__bb1p';d.style.cssText='position:fixed;z-index:99999;right:16px;bottom:16px;background:#2f353d;color:#fff;padding:10px 14px;border-radius:4px;font:13px Arial;box-shadow:0 4px 16px rgba(0,0,0,.3);max-width:380px;line-height:1.4';document.body.appendChild(d)}d.textContent=t};
 if(!/pms-web\.ptscmc\.com\.vn$/.test(location.host)){say('BB1: open PMS (pms-web.ptscmc.com.vn), sign in, then click this bookmark there.');return 'not on PMS'}
 const relogin=why=>{say('BB1: '+why+' - opening the PMS login page. Sign in (Chrome fills in your saved password), then click BB1 PMS pull again.');setTimeout(()=>{try{localStorage.removeItem('LOGIN_INFO')}catch(e){}location.href=location.origin+'/'},2500);return 'sign-in needed'};
 let tok=null;try{const li=JSON.parse(localStorage.getItem('LOGIN_INFO')||'{}');tok=Object.values(li).find(v=>typeof v==='string'&&v.startsWith('eyJ'))}catch(e){}
 if(!tok)return relogin('not signed in to PMS');
 try{const pl=JSON.parse(atob(tok.split('.')[1].replace(/-/g,'+').replace(/_/g,'/')));if(pl.exp&&pl.exp*1000<Date.now()+60000)return relogin('your PMS sign-in has expired')}catch(e){}
 const col=f=>({Field:f,Type:null,Label:f,Method:'',Methodvalue:0,VisibleInExport:true});
 const body=(sort,cols)=>({PageSize:200000,SkipRecords:0,TakeRecords:200000,CurrentPage:1,SearchString:null,IsGetData:true,IsWrapText:true,IsAdjustToContents:true,IsThemeStyle:true,ColumnId:'Id',SortColumns:[sort],
  RulesDefault:{Condition:'AND',Field:null,Id:null,Input:null,Operator:null,Rules:[{Condition:null,Field:'FacilityCode',Id:null,Input:null,Operator:'In',Rules:null,Type:'string',Value:M.fac}],Type:null,Value:null},
  RulesTool:null,DefaultValues:{TagGroup:'ExpandAll'},Columns:cols.map(col)});
 const F=window.__origFetch||window.fetch;
 const get=async(path,sort,cols)=>{const r=await F(location.origin+path,{method:'POST',headers:{'Authorization':'Bearer '+tok,'Content-Type':'application/json','dateformat':(localStorage.getItem('DATE_FORMAT_CLIENT')||'').replace(/"/g,'')},body:JSON.stringify(body(sort,cols))});
  if(r.status===401){const e=new Error('signed out');e.relogin=1;throw e}
  if(!r.ok)throw new Error(path.split('/').pop()+' answered HTTP '+r.status);const j=await r.json();return Array.isArray(j)?j:(j.data||[])};
 const ok=M.ok;
 try{
  say(`BB1 ${mod}: reading checksheets from PMS...`);
  const IC=['SubSystemNo','SubSystemDescription','TagNo','TagDescription','DisciplineCode','CheckSheetType','CompleteDate','PlanFinish','SubContractor'];
  const itr=(await get('/api/PrecomChecksheet/LoadChecksheetOverviewSummary','SubSystemNo asc',IC)).filter(r=>r.TagNo&&ok(r.SubSystemNo)).map(r=>IC.map(k=>r[k]??null));
  say('BB1: reading the punch list...');
  const PC=['SubSystemNo','PunchListNo','TagNo','Category','DefectDescription','ActionBy','DisciplineCode','Phase','ExpectedClearanceDate','Status','CompleteDate'];
  const plAll=(await get('/api/PrecomChecksheet/LoadPunchListSummary','SubSystemNo asc',PC)).filter(r=>r.PunchListNo&&ok(r.SubSystemNo));
  const pl=plAll.filter(r=>String(r.Status)==='0').map(r=>PC.slice(0,9).map(k=>k==='DefectDescription'?String(r[k]||'').replace(/\s+/g,' ').slice(0,200):(r[k]??null)));
  /* closed punch, for the pop-up tables (user 02-Jan-27) */
  const plc=plAll.filter(r=>String(r.Status)==='1').map(r=>[...PC.slice(0,8),'CompleteDate'].map(k=>k==='CompleteDate'?(r[k]?String(r[k]).slice(0,10):null):k==='DefectDescription'?String(r[k]||'').replace(/\s+/g,' ').slice(0,160):(r[k]??null)));
  const pls={};plAll.forEach(r=>{const k=r.SubSystemNo+'|'+r.DisciplineCode+'|'+String(r.Category||'').toUpperCase();const v=pls[k]=pls[k]||[0,0];v[1]++;if(String(r.Status)==='0')v[0]++});
  say('BB1: reading certificates...');
  const CC=['PrecomSubSystem','DisciplineCode','CertificateName','ActualFinishDate','PlanFinishDate'];
  const ct=(await get('/api/SystemCompletion/LoadCertificateListSummary','PrecomSubSystem asc',CC)).filter(r=>r.CertificateName&&ok(r.PrecomSubSystem)).map(r=>CC.map(k=>r[k]??null));
  say('BB1: reading FTPs...');
  const FC=['subSystemNo','tagNo','tagDescription','disciplineCode','progress','completeDate','planStart','planFinish'];
  const ftp=(await get('/api/SystemCompletion/LoadFTPListSummary','SubSystemNo asc',['TagNo'])).filter(r=>r.tagNo&&ok(r.subSystemNo)).map(r=>FC.map(k=>r[k]??null));
  const at=new Date(),p=n=>String(n).padStart(2,'0');
  const out={source:'BB1 PMS live',version:2,module:mod,facility:M.fac,at:at.toISOString(),counts:{checksheets:itr.length,punch_open:pl.length,punch_all:plAll.length,certificates:ct.length,ftp_rows:ftp.length,ftps:new Set(ftp.map(r=>r[1])).size},itr,pl,plc,pls,ct,ftp};
  const txt=JSON.stringify(out);
  if(dry){say('BB1: test run, nothing saved');return Object.assign({bytes:txt.length},out.counts)}
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'application/json'}));
  a.download=`${M.file} ${at.getFullYear()}${p(at.getMonth()+1)}${p(at.getDate())}-${p(at.getHours())}${p(at.getMinutes())}.json`;document.body.appendChild(a);a.click();a.remove();
  say(`BB1 ${mod}: saved "${a.download}" - ${itr.length} checksheets, ${pl.length} open punch, ${ct.length} certificates, ${ftp.length} FTP rows. Now click "Load PMS data" in the dashboard.`);
  return out.counts;
 }catch(e){if(e.relogin)return relogin('PMS signed you out');say('BB1 PMS pull failed: '+e.message+' - reload PMS, sign in again and retry.');return 'error '+e.message}
})()}