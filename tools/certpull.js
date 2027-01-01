/* BB1 certificate pull (user 01-Jan-27): runs on PMS > Certificate Overview with the user's own sign-in, as a bookmark or from the daily task.
   Way of working (user): page size 5K, filter CertificateName = DAC with an ActualFinishDate, then PMS's own download button, in batches of 30 (493 at once kept PMS loading for more than 5 minutes).
   Saves (1) "BB1 PMS certificates <stamp>.json" = every CC-DAC / PC-DAC with its PMS finish date and file id, (2) ZIP files with the uploaded certificates,
   made by PMS itself with its button "Download file uploaded". Default = certificates finished in the last 14 days and not saved before (new file id); {days:9999} = every one not saved before, {all:true} = everything in one ZIP. Nothing in PMS is changed. */
async function __bb1CertPull(o){o=Object.assign({all:false,only:null,few:30,days:14,dry:false,list:true},o||{});
 const W=ms=>new Promise(r=>setTimeout(r,ms)),say=t=>{let d=document.getElementById('__bb1c');if(!d){d=document.createElement('div');d.id='__bb1c';d.style.cssText='position:fixed;z-index:99999;right:16px;bottom:16px;background:#2f353d;color:#fff;padding:10px 14px;border-radius:4px;font:13px Arial;box-shadow:0 4px 16px rgba(0,0,0,.3);max-width:400px;line-height:1.4';document.body.appendChild(d)}d.textContent='BB1 certificates: '+t;window.__bb1cs=t};
 const until=async(f,ms,step)=>{for(let t=0;t<ms;t+=step||300){const v=f();if(v)return v;await W(step||300)}return null};
 if(!/pms-web\.ptscmc\.com\.vn$/.test(location.host)||!/CertificateList/.test(location.pathname)){say('open PMS > Operation > Certificate Overview, then click this bookmark there.');return{error:'not on Certificate Overview'}}
 if(window.__bb1cr){say('already running');return{error:'already running'}}window.__bb1cr=true;
 const P=n=>String(n).padStart(2,'0'),at=new Date(),ts=`${at.getFullYear()}${P(at.getMonth()+1)}${P(at.getDate())}-${P(at.getHours())}${P(at.getMinutes())}`;
 const save=(b,n)=>{const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=n;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),120000)};
 try{
  let tok=null;try{tok=Object.values(JSON.parse(localStorage.getItem('LOGIN_INFO')||'{}')).find(v=>typeof v==='string'&&v.startsWith('eyJ'))}catch(e){}
  if(!tok){say('sign in to PMS first.');return{error:'sign-in needed'}}
  say('reading the certificate list...');
  const col=f=>({Field:f,Type:null,Label:f,Method:'',Methodvalue:0,VisibleInExport:true}),CC=['PrecomSubSystem','DisciplineCode','CertificateName','ActualFinishDate','FileLocation'];
  const r=await(window.__origFetch||fetch)(location.origin+'/api/SystemCompletion/LoadCertificateListSummary',{method:'POST',headers:{Authorization:'Bearer '+tok,'Content-Type':'application/json',dateformat:(localStorage.getItem('DATE_FORMAT_CLIENT')||'').replace(/"/g,'')},body:JSON.stringify({PageSize:200000,SkipRecords:0,TakeRecords:200000,CurrentPage:1,SearchString:null,IsGetData:true,IsWrapText:true,IsAdjustToContents:true,IsThemeStyle:true,ColumnId:'Id',SortColumns:['PrecomSubSystem asc'],RulesDefault:{Condition:'AND',Field:null,Id:null,Input:null,Operator:null,Rules:[{Condition:null,Field:'FacilityCode',Id:null,Input:null,Operator:'In',Rules:null,Type:'string',Value:'CPP TOPSIDE'}],Type:null,Value:null},RulesTool:null,DefaultValues:{TagGroup:'ExpandAll'},Columns:CC.map(col)})});
  if(r.status===401){say('your PMS sign-in has expired: sign in again.');return{error:'sign-in needed'}}if(!r.ok)throw new Error('PMS answered HTTP '+r.status);
  const j=await r.json(),L=(Array.isArray(j)?j:j.data||[]).filter(x=>x.DisciplineCode&&/-(CC|PC)-DAC$/.test(x.CertificateName||'')&&!/^CPPT-00/.test(x.PrecomSubSystem||''));
  if(!L.length)throw new Error('the certificate list is empty');
  const K=x=>x.PrecomSubSystem+'|'+x.CertificateName;let old={};try{old=JSON.parse(localStorage.getItem('BB1_CERTS')||'{}')}catch(e){}
  const want=new Map(L.filter(x=>x.FileLocation&&(o.only?o.only.includes(K(x)):o.all||old[K(x)]!==x.FileLocation&&Date.now()-Date.parse(x.ActualFinishDate)<o.days*864e5)).map(x=>[K(x),x.FileLocation])),n0=want.size;
  const res={at:at.toISOString(),dac:L.length,signed:L.filter(x=>x.ActualFinishDate).length,files:L.filter(x=>x.FileLocation).length,to_download:n0,zips:[]};
  if(o.dry){say(`${res.files} certificates on PMS, ${n0} not saved yet`);return res}
  if(o.list)save(new Blob([JSON.stringify({source:'BB1 PMS certificates',version:1,facility:'CPP TOPSIDE',at:res.at,columns:['sub','disc','certificate','actual','file','in this pull'],rows:L.map(x=>[...CC.map(k=>x[k]??null),want.has(K(x))?1:0])})],{type:'application/json'}),`BB1 PMS certificates ${ts}.json`);
  if(!n0){say('nothing new in PMS. List saved.');return res}
  const rest=o.all?[]:[...want.keys()].slice(o.few);rest.forEach(k=>want.delete(k));
  /* table: load CPP TOPSIDE when nothing is shown yet */
  const vis=(q,re)=>[...document.querySelectorAll(q)].filter(e=>e.offsetParent&&re.test(e.textContent.trim())),box=()=>document.querySelector('.table-scroll'),tb=()=>[...document.querySelectorAll('.BDataTable')].find(t=>t.querySelector('.table-scroll')&&/CertificateName/.test(t.innerText));
  if(!tb()){say('loading the CPP TOPSIDE table...');vis('a',/^more_horiz$/)[0].click();
   const row=await until(()=>[...document.querySelectorAll('tr')].find(t=>t.offsetParent&&t.innerText.trim()==='CPP TOPSIDE'&&t.querySelector('input')),15000);if(!row)throw new Error('facility list did not open: choose CPP TOPSIDE and Load data yourself, then click again');
   row.querySelector('input').click();await W(700);(vis('button,a',/^select$/i)[0]).click();await W(1200);vis('button,a',/^load data$/i)[0].click();if(!await until(tb,60000))throw new Error('the table did not load')}
  await W(1500);let Tl=tb();const T=()=>(Tl=tb()||Tl),sc=()=>T().querySelector('.table-scroll'),rows=()=>[...sc().querySelectorAll('tr')].filter(t=>t.querySelector('td input[type=checkbox]'));
  const cnt=()=>+((T().innerText.match(/-[\d,]+ of ([\d,]+)/)||[])[1]||'0').replace(/,/g,''),num=()=>+((T().innerText.match(/(\d+) row\(s\) selected/)||[])[1]||0),btn=re=>[...T().querySelectorAll('a')].find(a=>re.test(a.textContent.trim()));
  const key=t=>{const c=[...t.cells].map(x=>x.innerText.trim());return(c.find(x=>/^CPPT-\d\d-\d\d$/.test(x))||'')+'|'+(c.find(x=>/-(CC|PC)-DAC$/.test(x))||'')};
  if(num()&&btn(/^close$/)){btn(/^close$/).click();await until(()=>!num(),8000)}
  /* 1. page size 5K  2. DAC only  3. with a finish date */
  say('page size 5K, DAC with a finish date...');const sz=[...T().querySelectorAll('select')].find(x=>[...x.options].some(p=>p.text==='5K')),v5=[...sz.options].find(p=>p.text==='5K').value;
  if(sz.value!==v5){sz.value=v5;sz.dispatchEvent(new Event('change',{bubbles:true}));await until(()=>new RegExp('1-'+cnt()+' of').test(T().innerText.replace(/,/g,'')),30000)}
  const hd=()=>[...T().querySelectorAll('thead tr')].filter(t=>t.cells.length>5)/* the filter window has its own small table */,H=()=>[...hd()[0].cells].map(c=>c.innerText.trim().split('\n')[0]);
  if(hd().length<2){[...T().querySelectorAll('a')].find(a=>a.offsetParent&&/filter/i.test(a.innerHTML)).click();if(!await until(()=>hd().length>1,8000))throw new Error('the filter row did not open')}
  {const f=hd()[1].cells[H().indexOf('CertificateName')].querySelector('input'),c=cnt();if(f.value!=='-DAC'){f.focus();f.value='-DAC';['input','change'].forEach(e=>f.dispatchEvent(new Event(e,{bubbles:true})));await until(()=>cnt()!==c,20000)}}
  const goal=L.filter(x=>x.ActualFinishDate).length;
  if(cnt()>goal+60){const c=cnt(),a=[...hd()[1].cells[H().indexOf('ActualFinishDate')].querySelectorAll('a')].pop();a.click();
   const ap=await until(()=>vis('button,a',/^apply$/i).find(b=>{let m=b;while(m&&!/Select All/.test(m.innerText))m=m.parentElement;return m&&m.tagName!=='BODY'}),15000);if(!ap)throw new Error('the date filter did not open');
   let m=ap;while(!/Select All/.test(m.innerText))m=m.parentElement;const s2=[...m.querySelectorAll('*')].find(e=>e.scrollHeight>e.clientHeight+40&&e.clientHeight>200);if(s2){s2.scrollTop=s2.scrollHeight;await W(1200)}
   const bl=[...m.querySelectorAll('tr')].find(t=>t.querySelector('input')&&/^\(?blanks?\)?$/i.test(t.innerText.trim()));if(bl&&bl.querySelector('input').checked){bl.querySelector('input').click();await W(700)}ap.click();await until(()=>cnt()!==c,20000)}
  res.in_table=cnt();
  /* PMS remembers the first handler it calls, so one hand-over function stays in place. Everything = PMS saves its own ZIP; a few = saved under our name */
  let got=null;const big=o.all;
  if(!window.__bb1dh){const a=window.B_DownloadFile,b=window.B_DownloadFile_NewWindown;window.B_DownloadFile=k=>window.__bb1h?window.__bb1h(k,a):a(k);window.B_DownloadFile_NewWindown=k=>window.__bb1h?window.__bb1h(k,b):b(k);window.__bb1dh=true}
  window.__bb1h=async(k,orig)=>{if(big){orig(k);got='pms';return}try{const f=await(window.__origFetch||fetch)('api/App/DownloadFile?downloadKey='+k);got=f.ok?await f.blob():new Error('HTTP '+f.status)}catch(e){got=e}};
  const done=[];
  if(big){T().querySelector('thead input[type=checkbox]').click();if(!await until(()=>num()>=cnt(),20000))throw new Error('could not select all rows');done.push(...want.keys())}
  else for(let y=0,e=0;want.size>done.length;){sc().scrollTop=y;let s='';for(let i=0;i<20;i++){await W(120);const a=rows().map(key).join();if(rows().length&&a===s&&i>1)break;s=a}
   for(const t of rows()){const k=key(t),i=t.querySelector('input');if(!want.has(k)||done.includes(k)||!i)continue;const n=num();i.click();if(!await until(()=>num()===n+1,8000,60))throw new Error('could not tick '+k);done.push(k);say(`ticked ${done.length} of ${n0}`)}
   if(y+sc().clientHeight>=sc().scrollHeight-4){if(++e>1)break}else e=0;y=Math.min(y+Math.max(200,sc().clientHeight-130),sc().scrollHeight-sc().clientHeight)}
  if(!done.length)throw new Error('none of the new certificates is in the table');
  {const t0=Date.now(),iv=setInterval(()=>say(`PMS is packing ${done.length} certificates... ${Math.round((Date.now()-t0)/1000)} s. Keep this tab open`),1000);try{vis('button,a',/^download file uploaded$/i)[0].click();await until(()=>got,2400000,500)}finally{clearInterval(iv)}}
  if(!got||got instanceof Error)throw new Error('PMS gave no file: '+(got?got.message:'no answer. Reload the page (F5) and click again'));
  if(got!=='pms'){const nm=`BB1 PMS certificates ${ts}${P(new Date().getSeconds())}${/zip/.test(got.type)?'.zip':' '+done[0].replace('|','_')+'.pdf'}`;save(got,nm);res.zips.push([nm,done.length,got.size])}else res.zips.push(['Certificate_Uploaded_BB_<date>.zip (PMS name)',done.length,null]);
  done.forEach(k=>{old[k]=want.get(k);want.delete(k)});localStorage.setItem('BB1_CERTS',JSON.stringify(old));const saved=done.length;
  res.not_found=[...want.keys()];if(rest.length){window.__bb1cr=false;await W(1500);const n=await __bb1CertPull(Object.assign({},o,{only:rest,list:false}));if(n.error)return{error:n.error,zips:res.zips};res.zips.push(...n.zips);res.not_found.push(...n.not_found);return res}say(`finished: ${saved} certificates in ${res.zips.length} file(s)${want.size?`, ${want.size} not found in the table`:''}. See your download folder.`);return res
 }catch(e){say('stopped: '+e.message+'. Click the bookmark again to go on with the rest.');return{error:e.message}}
 finally{window.__bb1h=null;window.__bb1cr=false}}
