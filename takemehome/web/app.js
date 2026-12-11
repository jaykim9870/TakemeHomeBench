const $=id=>document.getElementById(id);let rows=[],token='',selected=localStorage.getItem('tower-review-selection')||'',loaded='',detail=null,timer=null,busy=false;const names={plains:'평원',desert:'사막',ice:'설원',savanna:'사바나',twin:'쌍탑',terraced:'계단탑',gable:'박공지붕탑',timber:'목조탑',battlement:'성벽탑'};const filters=['biome','site','tower','route'];
function options(id,values){let old=$(id).value||localStorage.getItem('tower-review-'+id)||'';$(id).replaceChildren(new Option('전체',''),...values.map(v=>new Option(names[v]||v,v)));if(values.includes(old))$(id).value=old;}
function eligible(r){return filters.every(k=>!$(k).value||r[k]===$(k).value)&&($('status').value==='all'||$('status').value==='complete'&&r.complete||$('status').value==='unreviewed'&&r.complete&&!r.verified||$('status').value==='verified'&&r.complete&&r.verified)}
function clearSelection(){
 stop();selected='';loaded='';detail=null;localStorage.removeItem('tower-review-selection');
 $('title').textContent='표시할 완료 에피소드가 없습니다';
 for(let id of ['meta','saved','error','audit','frameLabel','groupInfo'])$(id).textContent='';
 $('representativeLabel').hidden=true;$('content').hidden=true;$('verified').checked=false;$('verified').disabled=true;
 for(let id of ['playimage','reference','return','bev'])$(id).removeAttribute('src');
 for(let id of ['original','auditLink'])$(id).removeAttribute('href');
 $('frame').value=0;$('frame').max=0;
}
function render(){
 const a=rows.filter(eligible);
 // Keep the current asset (and playback) only while it remains in the list.
 const target=a.find(r=>r.id===selected)||a.find(r=>r.complete);
 if(!target)clearSelection();
 $('matched').textContent=`표시 ${a.length}건`;
 const frag=document.createDocumentFragment();
 for(const r of a){
  const b=document.createElement('button');
  b.textContent=`${r.complete?(r.verified?'✓ Verified':'완료 · 미검수'):(r.failed?'실패':'대기/진행')}${r.regeneration_pending?' · 재생성 예정':''} | ${r.site} · ${r.tower} · ${r.route}`;
  b.dataset.id=r.id;b.className=r.id===target?.id?'selected':'';
  b.onclick=()=>select(r.id);frag.appendChild(b);
 }
 $('list').replaceChildren(frag);
 if(target)select(target.id,true);
}
function stop(){clearInterval(timer);timer=null;$('play').textContent='재생'}
function frame(i){if(!detail?.frames.length)return;let f=detail.frames[i];$('playimage').src=`/api/review/media?key=${loaded}&asset=frame-${String(f).padStart(4,'0')}`;$('frame').value=i;$('frameLabel').textContent=`프레임 ${f}`;}
async function select(id,refresh=false){let r=rows.find(r=>r.id===id);if(!r)return;selected=id;renderRepresentative(r);localStorage.setItem('tower-review-selection',id);$('title').textContent=`${r.site} · ${names[r.tower]||r.tower} · ${r.route}`;$('meta').textContent=`${r.frames}장 | 장면 ${r.scene_label}${r.regeneration_pending?' · 재생성 예정 (대표 검수 제외)':''} | 자동 검산: ${r.complete?'통과':r.failed?'실패':'미완료'} | 버전 ${(r.key||r.scene).slice(0,12)}`;$('verified').disabled=busy||!r.complete;$('verified').checked=!!r.verified;if(!refresh)for(let b of $('list').children)b.classList.toggle('selected',b.dataset.id===r.id);if(loaded===(r.key||id))return;stop();detail=null;loaded=r.key||id;$('saved').textContent='';$('content').hidden=true;if(!r.complete)return;let key=r.key;try{let x=await fetch('/api/review/detail?key='+key);if(!x.ok)throw Error('검토 자료를 불러오지 못했습니다.');let d=await x.json();if(loaded!==key)return;detail=d;for(let n of ['reference','return','bev']){$(n).hidden=!d.assets[n];if(d.assets[n])$(n).src=d.assets[n]}$('original').href=d.assets.original;$('auditLink').href=d.assets.audit;$('audit').textContent=JSON.stringify(d.audit,null,2);$('frame').max=Math.max(0,d.frames.length-1);frame(0);$('content').hidden=false;$('error').textContent='';}catch(e){if(loaded===key)$('error').textContent=e.message}}
async function poll(){try{let x=await fetch('/api/review/list?mode='+$('mode').value,{cache:'no-store'});if(!x.ok)throw Error('서버에 연결할 수 없습니다.');let d=await x.json();rows=d.rows;token=d.token;$('counts').textContent=`${$('mode').value==='groups'?'대표 그룹':'에피소드'} 완료 ${d.complete}/${d.total}${d.excluded_groups?' · 재생성 예정 '+d.excluded_groups+'그룹 제외 (전체 '+d.planned_groups+')':''}${d.episode_total?' · 전체 에피소드 '+d.episode_complete+'/'+d.episode_total:''} · 자동 실패 ${d.failed} · 사용자 Verified ${d.verified} · 갱신 ${new Date(d.time*1000).toLocaleTimeString()}`;for(let k of filters)options(k,[...new Set(rows.map(r=>r[k]))].sort());render();}catch(e){$('error').textContent=e.message}}
for(let k of [...filters,'status'])$(k).onchange=()=>{localStorage.setItem('tower-review-'+k,$(k).value);render()};$('status').value=localStorage.getItem('tower-review-status')||'all';$('verified').onchange=async()=>{let key=loaded,value=$('verified').checked,r=rows.find(r=>r.id===selected),group=r?.group_key;busy=true;$('verified').disabled=true;$('saved').textContent='저장 중…';try{let x=await fetch(group?'/api/review/group-verified':'/api/review/verified',{method:'POST',headers:{'Content-Type':'application/json','X-Review-Token':token},body:JSON.stringify({key,verified:value,group_key:group})});let d=await x.json();if(!x.ok)throw Error(d.error);let r=rows.find(r=>r.key===key);if(r)r.verified=value;if(loaded===key)$('saved').textContent=value?'서버에 Verified 저장됨':'서버에서 Verified 해제됨';}catch(e){if(loaded===key){$('error').textContent=e.message;$('verified').checked=!value;$('saved').textContent='저장 실패'}}finally{busy=false;render();await poll()}};
function renderRepresentative(r){
 $('reviewLabel').textContent=r.group_mode?'그룹 Verified (대표 기준)':'개별 에피소드 Verified';
 $('groupInfo').textContent=r.group_mode?`대표: ${r.episode_id||'완료 대기'} · ${r.stale_representative?'버전 변경: 대표를 다시 선택해주세요':r.verified_source==='individual_episode'?'기존 개별 Verified 근거 활용 (다른 탑 미검수)':'그룹과 개별 검수는 별도 저장'}`:'';
 $('representativeLabel').hidden=!r.group_mode;
 $('representative').replaceChildren(new Option(r.stale_representative?'새 버전 대표 선택':'대표 선택',''),...(r.representatives||[]).map(x=>new Option(`${names[x.tower]||x.tower}${x.verified?' · 개별 Verified':''}`,x.key)));
 $('representative').value=r.key||'';
}
$('mode').value=localStorage.getItem('tower-review-mode')||'groups';
$('mode').onchange=()=>{localStorage.setItem('tower-review-mode',$('mode').value);clearSelection();poll()};
$('representative').onchange=async()=>{
 const r=rows.find(r=>r.id===selected),key=$('representative').value;if(!r||!key)return;
 try{const x=await fetch('/api/review/representative',{method:'POST',headers:{'Content-Type':'application/json','X-Review-Token':token},body:JSON.stringify({group_key:r.group_key,key})});const d=await x.json();if(!x.ok)throw Error(d.error);await poll()}catch(e){$('error').textContent=e.message}
};
$('play').onclick=()=>{if(timer){stop();return}if(!detail?.frames.length)return;$('play').textContent='정지';timer=setInterval(()=>frame((Number($('frame').value)+1)%detail.frames.length),100)};$('frame').oninput=()=>{stop();frame(Number($('frame').value))};$('playimage').onload=()=>{$('playimage').title=`원본 ${$('playimage').naturalWidth}×${$('playimage').naturalHeight} · 화면에 맞춰 확대`};poll();setInterval(poll,15000);
