"use strict";
const $ = s => document.querySelector(s);
const view = $("#view");
let ws, tab = "caps", groupId, moduleId, lastQuery = "", version = 0;
const node = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const add = (p, t, text, cls) => p.appendChild(node(t,text,cls));
function button(p,text,fn,cls) {
  const b=add(p,"button",text,cls); b.type="button";
  b.onclick=async()=>{ b.disabled=true; try { await fn(); } catch(e){notice(e.message);} finally{b.disabled=false;} };
  return b;
}
const short = id => id.slice(0,12);
const memberNames=new Map();
function labelMember(el){
  const id=el.dataset.member, name=memberNames.get(id);
  el.textContent=name?name+" · "+short(id):short(id);
  el.title=id;
}
function member(p,id){
  const el=add(p,"span");el.dataset.member=id;labelMember(el);return el;
}
function members(p,ids){
  ids.forEach((id,i)=>{if(i)p.append(", ");member(p,id);});
}
async function loadNames(){
  const {items}=await api("profiles");
  for(const p of items)memberNames.set(p.id,p.name);
  document.querySelectorAll("[data-member]").forEach(labelMember);
}
function waiting(p,g,e,action){
  const missing=g.members.filter(id=>!e.signers.includes(id));
  if(!missing.length)return;
  const line=add(p,"p","Waiting for ","meta");members(line,missing);line.append(" to "+action+".");
}
const notice = msg => {$("#notice").textContent=msg;};
async function api(op, data={}) {
  const res=await fetch("/node/ui/"+op,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const value=await res.json(); if(!res.ok) throw Error(value.error || "Request failed"); return value;
}
function field(p, label, tag="input", value="") {
  const l=add(p,"label",label); const e=add(l,tag); e.value=value; return e;
}
function form(p,title,action) {
  const f=add(p,"form"); if(title)add(f,"h3",title);
  f.onsubmit=async e=>{e.preventDefault(); const b=f.querySelector("[type=submit]"); b.disabled=true;
    try{await action();}catch(err){notice(err.message);}finally{b.disabled=false;} };return f;
}
function submit(f,text){const b=add(f,"button",text,"primary");b.type="submit";}
function fold(p,text){const d=add(p,"details");add(d,"summary",text);return d;}
const md=window.markdownit({html:false,linkify:false});
md.renderer.rules.image=(tokens,i)=>md.utils.escapeHtml(tokens[i].content);
function math(source,display){return katex.renderToString(source,{displayMode:display,output:"mathml",trust:false,throwOnError:false,maxExpand:500});}
md.inline.ruler.before("escape","beans_math",(s,silent)=>{
  const pos=s.pos; if(s.src[pos]!=="$")return false;
  const delim=s.src.startsWith("$$",pos)?"$$":"$"; let end=pos+delim.length;
  while((end=s.src.indexOf(delim,end))>=0 && s.src[end-1]==="\\") end+=delim.length;
  if(end<0 || end===pos+delim.length)return false;
  if(!silent){const t=s.push("beans_math","",0);t.content=s.src.slice(pos+delim.length,end);t.block=delim==="$$";}
  s.pos=end+delim.length;return true;
});
md.renderer.rules.beans_math=(ts,i)=>math(ts[i].content,ts[i].block);
function markdown(p,text){const e=add(p,"div",undefined,"prose");e.innerHTML=md.render(text);}
function cards(p,items,empty){
  if(!items.length){add(p,"p",empty,"empty");return;}
  for(const b of items){const a=add(p,"article");const r=add(a,"div",undefined,"row");
    add(r,"strong",b.description||b.goal,"goal");add(r,"span",b.reward+" credits","badge");
    add(a,"p",b.owner+(b.kind==="task"?(b.publication?" · Published":" · Sprout only"):" · "+b.fee+" referral credits"),"meta");
    if(b.sprout && ws.groups.some(g=>g.id===b.sprout))button(a,"Open sprout",()=>{tab="caps";groupId=b.sprout;moduleId=null;capabilitySection="tasks";draw();},"link");
    const d=fold(a,"Request details");add(d,"code",b.id);add(d,"p",b.env,"meta");
    if(b.kind==="task"){add(d,"pre",b.goal);members(add(d,"p","Required signatures: ","wrap"),b.required);}
    if(b.domain!=null)add(d,"pre",b.arg+" : "+b.domain);}
}
async function search(){
  add(view,"h1","Bounties & open tasks");const f=add(view,"form",undefined,"search");
  const q=add(f,"input");q.type="search";q.placeholder="Search by description, goal or sprout";q.setAttribute("aria-label","Search open bounties");q.value=lastQuery;
  submit(f,"Search"); const meta=add(view,"p","","meta");const box=add(view,"div");
  async function run(){const v=++version;lastQuery=q.value;meta.textContent="Searching peers…";
    try{const r=await api("search",{text:q.value});if(v!==version)return;
      meta.textContent=r.items.length+" open · "+r.nodes+" responding nodes"+(r.partial?" · Partial mesh results":"");
      box.replaceChildren();cards(box,r.items,"No matching open tasks or bounties.");}catch(e){if(v===version)meta.textContent=e.message;}}
  f.onsubmit=e=>{e.preventDefault();run();};await run();
}
async function library(){
  const v=version;
  const catalog=await api("notes");if(version!==v)return;
  view.replaceChildren();
  button(view,"Back to sprouts",draw,"link");add(view,"h1","Note library");
  for(const path of catalog.project){
    const entry=add(view,"article");button(entry,path,async()=>{
      const text=await api("project-note",{path});noteReader(path,text,"Project file");
    },"link");add(entry,"p","Project file","meta");
  }
  const seen=new Set();
  for(const n of catalog.published){
    const key=n.group?n.path:n.owner+"/"+n.path;
    if(seen.has(key))continue;seen.add(key);
    const a=add(view,"article");button(a,n.title||n.path,async()=>{
      const text=await api("published-note",n);noteReader(n.title||n.path,text,n.capability||n.name);
    },"link");add(a,"p",n.capability||n.name,"meta");
  }
  if(catalog.partial)add(view,"p","Some peers could not be searched.","meta");
}
function noteReader(title,text,scope){
  version++;view.replaceChildren();button(view,"Note library",library,"link");add(view,"h1",title);add(view,"p",scope,"meta");markdown(view,text);
}
async function openGroupModule(g,m){
  const v=version;notice("Fetching group updates…");const missing=await api("refresh",{gid:g.id});if(version!==v)return;
  tab="caps";groupId=g.id;moduleId=m.id;await refresh();
  if(missing.length)notice("Showing the local replica. Some members could not be reached.");
}
function pendingReviews(workspace){
  return workspace.groups.flatMap(g=>g.events.filter(e=>e.kind!=="chat"&&!(e.kind==="proof"&&g.tasks.some(t=>t.id===e.parents[0]&&t.closed&&t.reward))&&!e.committed&&!e.signers.includes(workspace.identity.id)).map(e=>({g,e})));
}
function reviewPage(group){
  add(view,"h2","Approvals");const proposals=pendingReviews(ws).filter(({g})=>g.id===group.id);
  if(!proposals.length)add(view,"p","No changes are waiting for your signature.","empty");
  for(const {g,e} of proposals){
    const module=g.events.find(m=>m.id===e.module);
    const a=add(view,"article");add(a,"h2",e.description||g.tasks.find(t=>t.id===e.parents[0])?.description||e.title||module?.title||(e.kind==="unseed"?"Stop seeding":"Group change"));
    add(a,"p",g.name+" · "+(e.format||e.kind)+" · "+status(g,e),"meta");
    if(e.capability)add(a,"p","Associated capability: "+g.events.find(c=>c.id===e.capability)?.title);
    if(e.kind==="publish-task")add(a,"p","Signing allows this task to appear in public mesh searches.");
    if(e.kind==="allocation")showAmounts(a,e.amounts);
    if(e.term){const line=add(a,"p","Your signature is needed on the proof from ");member(line,e.author);add(a,"pre",e.term);}
    if(e.object)add(a,"pre",e.title+" · "+e.object+" · source "+e.source);
    if(e.publish)add(a,"p","This revision will be published to peers.");
    if(e.kind==="unseed")add(a,"p","Stop seeding "+short(e.parents[0]));
    if(e.reference)add(a,"p",e.reference);if(e.text!==undefined)markdown(a,e.text);
    if(e.kind==="git-public")add(a,"p","Approving publishes this commit and its complete reachable Git history to anyone who knows the sprout ID.");
    if(e.kind==="git-change")add(a,"p",e.ref+" → main · "+e.commit,"wrap");
    const diff=fold(a,"Review Git diff");
    diff.ontoggle=async()=>{if(diff.open && !diff.querySelector("pre")){
      try{const result=await api("git-diff",{gid:g.id,event:e.id});add(diff,"pre",result.commit+"\n"+result.diff);}
      catch(error){notice(error.message);}
    }};
    const details=fold(a,"Review signed proposal");add(details,"pre",JSON.stringify(e,null,2));
    button(a,"Approve and sign",async()=>{await api("approve",{gid:g.id,event:e.id});await refresh();notice("Approval recorded. The node will replicate your signature.");},"primary");
  }
}
function updateBadge(snapshot){
  const n=pendingReviews(snapshot).length;
  const button=document.querySelector('[data-tab="caps"]');
  button.textContent="Sprouts"+(n?" ("+n+")":"");
}

function groupForms(){
  const create=fold(view,"Create a sprout");const f=form(create,"",async()=>{
    groupId=await api("create",{name:name.value,members:members.value.trim().split(/\s+/).filter(Boolean)});
    moduleId=null;capabilitySection="members";await refresh();});const name=field(f,"Sprout name");name.required=true;
  const members=field(f,"Invited member fingerprints (one per line)","textarea");submit(f,"Create sprout");
  const join=fold(view,"Join a sprout");const j=form(join,"",async()=>{
    groupId=await api("join",{invite:invite.value});moduleId=null;await refresh();});const invite=field(j,"Invitation");invite.required=true;submit(j,"Join sprout");
}
function groupList(){
  add(view,"h1","Sprouts");groupForms();
  button(view,"Browse project and published notes",library,"link");
  for(const g of [...ws.groups].sort((a,b)=>a.name.localeCompare(b.name))){
    const a=add(view,"article");button(a,g.name,async()=>{groupId=g.id;moduleId=null;capabilitySection="modules";await refresh();},"link");
    const count=pendingReviews(ws).filter(r=>r.g.id===g.id).length;
    add(a,"p",g.members.length+" members · "+g.events.filter(e=>e.format==="markdown"&&e.committed).length+
      " note sub-capabilities · "+g.seeding.length+" seed authorizations"+(count?" · "+count+" to approve":""),"meta");
  }
}
async function append(g,event){await api("append",{gid:g.id,event}); await refresh();notice("Event stored. The group view shows its signature count.");}
function seedPolicy(g){
  add(view,"h2","Seeding");
  if(!g.seeding.length)add(view,"p","No objects are currently authorized for seeding.","meta");
  for(const eid of g.seeding){
    const e=g.events.find(x=>x.id===eid), mod=g.events.find(x=>x.id===e.module);
    const path="cap-seeds/"+g.id+"/"+eid+"/"+(e.kind==="seed"?"object":"note.md");
    const a=add(view,"article");add(a,"strong",e.title||mod?.title||"Published note");
    add(a,"p",ws.objects[path]?"Serving · "+short(ws.objects[path]):"Waiting for object bytes","meta");
    if(!g.events.some(x=>x.kind==="unseed"&&x.parents.includes(eid)))
      button(a,"Propose withdrawal",()=>append(g,{kind:"unseed",parents:[eid]}));
  }
  if(!g.committed)return;
  const f=form(fold(view,"Propose an object to seed"),"",()=>append(g,{kind:"seed",title:title.value,
    source:source.value,object:hash.value,parents:[g.id]}));
  const pick=field(f,"Choose a local published object","select");add(pick,"option","Enter a peer object").value="";
  for(const [path,h] of Object.entries(ws.objects)){const o=add(pick,"option",path);o.value=path;}
  const title=field(f,"Object name"),hash=field(f,"SHA-256 digest"),source=field(f,"Source peer fingerprint","input",ws.identity.id);
  for(const el of [title,hash,source])el.required=true;
  pick.onchange=()=>{if(pick.value){title.value=pick.value;hash.value=ws.objects[pick.value];source.value=ws.identity.id;}};
  submit(f,"Propose and sign");
}
let capabilitySection="modules";
function taskForm(g,parent){
  if(g.committed){
    const f=form(fold(view,parent===g.id?"Create task or bounty":"Create subtask"),"",()=>append(g,{kind:"task",parents:[parent],
      description:desc.value,goal:goal.value,reward:Number(reward.value),required:checks.filter(x=>x.checked).map(x=>x.value)}));
    const desc=field(f,"Description","textarea");desc.required=true;
    const goal=field(f,"Lean goal","input","Unit");goal.required=true;
    const reward=field(f,"Reward in credits (0 for a task)","input","0");reward.type="number";reward.min=0;
    const signers=add(f,"fieldset");add(signers,"legend","Members required to sign the proof");
    const checks=g.members.map(id=>{const l=add(signers,"label",undefined,"check");const c=add(l,"input");
      c.type="checkbox";c.value=id;c.checked=id===ws.identity.id;member(l,id);return c;});
    submit(f,"Propose task");
  }
}
function taskPage(g){
  add(view,"h2","Tasks & bounties");taskForm(g,g.id);
  for(const t of g.tasks){
    const a=add(view,"article");add(a,"h3",t.description);
    add(a,"p",(t.closed?"Completed":t.committed?"Open":"Awaiting task approval")+" · "+t.reward+" credits · "+
      (t.publication?"Published":t.publishing?"Publication pending":"Sprout only"),"meta");
    add(a,"pre",t.goal);members(add(a,"p","Required signatures: ","wrap"),t.required);
    if(!t.committed)waiting(a,g,g.events.find(e=>e.id===t.id),"approve this task");
    const publication=g.events.find(e=>e.kind==="publish-task"&&e.parents[0]===t.id);
    if(publication&&!t.publication)waiting(a,g,publication,"approve publication");
    if(!t.closed&&t.committed){
      if(!t.publishing)button(a,"Propose mesh publication",()=>append(g,{kind:"publish-task",parents:[t.id]}));
      const refs=g.events.filter(e=>e.kind==="reference"&&e.parents[0]===t.id&&e.committed &&
        g.events.some(target=>target.id===e.parents[1]&&["proof","binding","task"].includes(target.kind)));
      const f=form(fold(a,"Submit a proof"),"",()=>append(g,{kind:"proof",parents:[t.id],term:term.value,uses:checks.filter(c=>c.checked).map(c=>c.value)}));
      const checks=refs.map(ref=>{const l=add(f,"label",ref.title,"check");const c=add(l,"input");c.type="checkbox";c.value=ref.id;return c;});
      const term=field(f,"Lean term","textarea");term.required=true;submit(f,"Check and sign submission");
    }
    const payout=g.points.entries.find(entry=>entry.kind==="bounty"&&entry.id===t.id);
    if(payout)showAmounts(a,payout.amounts,"Paid");
    for(const id of t.proofs){
      const e=g.events.find(x=>x.id===id);add(a,"pre",e.term);
      add(a,"p",t.required.filter(key=>e.signers.includes(key)).length+"/"+t.required.length+" required signatures · "+status(g,e),"meta");
      if(!t.closed && !e.committed){
        const needed=t.required.filter(key=>!e.signers.includes(key));
        if(needed.length){const line=add(a,"p","Waiting for ");members(line,needed);line.append(" to sign the proof from ");member(line,e.author);}
        else waiting(a,g,e,"replicate this proof");
      }
      if(!t.closed && !e.committed && t.required.includes(ws.identity.id) && !e.signers.includes(ws.identity.id))
        button(a,"Sign this proof",async()=>{await api("approve",{gid:g.id,event:id});await refresh();});
    }
  }
  const requests=ws.requests.filter(b=>b.sprout===g.id||(!b.sprout&&g.service==="proof-requests"));
  if(requests.length)cards(view,requests,"");
  if(!g.tasks.length&&!requests.length)add(view,"p","This sprout has no tasks yet.","empty");
}
function showAmounts(container,amounts,verb="Award"){
  for(const [member,n] of Object.entries(amounts))
    members(add(container,"p",verb+" "+n+" points to ","wrap"),[member]);
}
function pointsPage(g){
  add(view,"h2","Sprout points");
  add(view,"p",g.points.total+" total points");
  const table=add(view,"table",undefined,"balances");
  const head=add(add(table,"thead"),"tr");
  for(const title of ["Member","Points","Share"])add(head,"th",title);
  const body=add(table,"tbody");
  for(const [member,b] of Object.entries(g.points.members)){
    const row=add(body,"tr");const who=add(row,"td",undefined,"wrap");members(who,[member]);if(member===ws.identity.id)who.append(" (you)");
    add(row,"td",b.points);add(row,"td",b.percent.toFixed(2)+"%");
  }
  if(g.committed){
    const f=form(fold(view,"Allocate points"),"",()=>{
      const amounts={};
      for(const [id,input] of inputs)if(input.value && Number(input.value)>0)amounts[id]=Number(input.value);
      return append(g,{kind:"allocation",parents:[g.id],description:reason.value,amounts});
    });
    const reason=field(f,"Reason for the award");reason.required=true;reason.maxLength=1000;
    add(f,"p","Enter new points for each recipient. All members must sign this allocation.");
    const inputs=g.members.map(id=>{const input=field(f,"");member(input.parentElement,id);input.type="number";input.min=0;
      input.max=Number.MAX_SAFE_INTEGER;input.step=1;return [id,input];});
    submit(f,"Propose allocation");
  }
  add(view,"h3","Awards");
  if(!g.points.entries.length)add(view,"p","No points awarded yet.","empty");
  for(const e of g.points.entries){
    const a=add(view,"article");add(a,"strong",e.description);
    add(a,"p",e.kind==="bounty"?"Bounty payout":"Unanimous allocation","meta");showAmounts(a,e.amounts,"Awarded");
  }
  for(const e of g.events.filter(e=>e.kind==="allocation"&&!e.committed)){
    const a=add(view,"article");add(a,"strong",e.description);add(a,"p",status(g,e),"meta");showAmounts(a,e.amounts);
    if(!e.signers.includes(ws.identity.id))button(a,"Approve allocation",async()=>{await api("approve",{gid:g.id,event:e.id});await refresh();});
  }
}
function historyPage(g){
  const r=g.retention;
  add(view,"h2","Retained history");
  add(view,"p",r.active+" active events · "+r.discharged+" discharged · checkpoint "+r.generation);
  add(view,"p","Checkpoint "+r.checkpoint,"meta wrap");
  button(view,"Save a private copy",async()=>{
    const cache=await api("history-cache",{gid:g.id});
    const data=Uint8Array.from(atob(cache.data),c=>c.charCodeAt(0));
    const url=URL.createObjectURL(new Blob([data],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="beans-history-"+cache.checksum+".json";
    link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  add(view,"p","Each member signs the checkpoint. Active work and linked objects stay available. Delivered chat and completed work share a rolling window of 300 historical events.");
  button(view,g.cache_enabled?"Stop caching discharged content":"Keep a private cache of discharged content",async()=>{
    await api("history-settings",{gid:g.id,enabled:!g.cache_enabled});await refresh();
  });
  if(r.pending){
    const proposal=r.pending;add(view,"p","Proposed checkpoint · keep "+proposal.keep+" recent historical events · "+proposal.signers.length+"/"+g.members.length+" signatures");
    if(!proposal.signers.includes(ws.identity.id))button(view,"Approve checkpoint",async()=>{await api("approve",{gid:g.id,event:proposal.id});await refresh();});
  }
  if(!r.pending&&g.invite.startsWith(ws.identity.id+"/"))button(view,"Discharge eligible history now",async()=>{
    await api("compact",{gid:g.id});await refresh();notice("Checkpoint requested. Members verify it during synchronization.");
  });
}
let treeGroup=null, treePath=[];
function treePage(g){
  if(treeGroup!==g.id){treeGroup=g.id;treePath=[];}
  const events=new Map(g.events.map(e=>[e.id,e]));
  treePath=treePath.filter(x=>events.has(x.id));
  const here=treePath.at(-1)?.id||g.id, current=events.get(here);
  const title=e=>e.title||e.description||((e.kind==="proof"?e.term:e.kind)+" · "+short(e.id));
  const crumbs=add(view,"div",undefined,"section-tabs");
  button(crumbs,g.name,()=>{treePath=[];draw();});
  treePath.forEach((x,i)=>button(crumbs,x.label,()=>{treePath=treePath.slice(0,i+1);draw();}));
  if(current){
    add(view,"h2",title(current));add(view,"code",current.id);
    if(current.goal)add(view,"pre",current.goal);
    if(current.term)add(view,"pre",current.term);
    if(current.text)add(view,"pre",current.text);
  }
  for(const e of g.events.filter(e=>e.committed)){
    if(e.kind==="reference"){
      if(e.parents[0]!==here)continue;
      const target=events.get(e.parents[1]);if(!target)continue;
      button(view,e.title+" → "+title(target),()=>{treePath.push({id:target.id,label:e.title});draw();},"link");
    }else if(e.parents.includes(here) || (e.module===here && !e.parents.includes(here))){
      button(view,title(e),()=>{treePath.push({id:e.id,label:title(e)});draw();},"link");
    }
  }
  if(!g.committed)return;
  if(!current||current.kind==="task")taskForm(g,here);
  const f=form(fold(view,"Add a type or typed term"),"",()=>append(g,{kind:"binding",parents:[here],title:name.value,
    goal:type.value,...(value.value?{term:value.value}:{})}));
  const name=field(f,"Object name"),type=field(f,"Lean type"),value=field(f,"Lean term (optional)");
  name.required=type.required=true;submit(f,"Propose object");
  const link=form(fold(view,"Add named reference"),"",()=>append(g,{kind:"reference",parents:[here,target.value],title:alias.value}));
  const alias=field(link,"Variable name");alias.required=true;
  const target=field(link,"Existing object","select");
  for(const e of g.events.filter(e=>e.committed&&e.kind!=="reference"&&e.id!==here))add(target,"option",title(e)+" · "+short(e.id)).value=e.id;
  submit(link,"Propose reference");
}
function repositoryPage(g){
  add(view,"h2","Git repository");add(view,"code","bean://"+g.id);
  add(view,"p","Push a new proposals branch to request review. Unanimous approval advances main.");
  add(view,"pre","git clone bean://"+g.id+" sprout\n"+"git push origin HEAD:refs/heads/proposals/my-change");
  for(const e of g.events.filter(e=>e.kind==="git-change")){
    const a=add(view,"article");add(a,"h3",e.ref);add(a,"p",e.commit,"wrap");add(a,"p",status(g,e));
    button(a,"View commit diff",async()=>{const result=await api("git-diff",{gid:g.id,event:e.id});add(a,"pre",result.diff);});
    const publication=g.events.find(x=>x.kind==="git-public"&&x.parents[0]===e.id);
    if(publication)add(a,"p",publication.committed?"Public commit":"Publication awaiting approval");
    else if(e.committed){
      const d=fold(a,"Publish this commit");add(d,"p","Anyone with the sprout ID can fetch all files and ancestors reachable from this commit.");
      button(d,"Propose public access",()=>append(g,{kind:"git-public",commit:e.commit,parents:[e.id]}));
    }
  }
}
function groupPage(g){
  button(view,"All sprouts",()=>{groupId=null;moduleId=null;draw();},"link");add(view,"h1",g.name);
  const bar=add(view,"div",undefined,"row");add(bar,"span",g.votes+" / "+g.members.length+" members joined","badge");
  button(bar,"Sync group",async()=>{const missing=await api("refresh",{gid:g.id});await refresh();notice(missing.length?missing.length+" members unreachable":"Group synchronized");});
  if(!moduleId){
    const tabs=add(view,"div",undefined,"section-tabs");
    const pending=pendingReviews(ws).filter(r=>r.g.id===g.id).length;
    for(const [id,label] of [["tree","Object tree"],["repo","Git"],["tasks","Tasks & bounties"],["points","Points"],["modules","Notes and modules"],["seeds","Seeding"],["history","History"],["reviews","Approvals"+(pending?" ("+pending+")":"")],["members","Members"]]){
      const b=button(tabs,label,()=>{capabilitySection=id;draw();});b.setAttribute("aria-pressed",String(capabilitySection===id));}
    if(capabilitySection==="repo"){repositoryPage(g);return;}
    if(capabilitySection==="tree"){treePage(g);return;}
    if(capabilitySection==="history"){historyPage(g);return;}
    if(capabilitySection==="points"){pointsPage(g);return;}
    if(capabilitySection==="tasks"){taskPage(g);return;}
    if(capabilitySection==="members"){
      add(view,"h2","Members");for(const id of g.members){const p=add(view,"p",undefined,"meta wrap");member(p,id);add(p,"code",id);}
      const d=fold(view,"Invitation");add(d,"p",g.invite,"wrap");return;
    }
    if(capabilitySection==="reviews"){reviewPage(g);return;}
    if(capabilitySection==="seeds"){seedPolicy(g);return;}
  }
  const mods=g.events.filter(x=>x.kind==="module");
  if(!moduleId){
    const handler=ws.handlers.find(h=>h.name===g.service);
    if(handler)add(view,"pre",handler.domain+" → "+handler.goal);
    add(view,"h2","Notes and shared modules");
    for(const m of mods){const a=add(view,"article");button(a,m.title,async()=>{const v=version;notice("Fetching group updates through the mesh…");const missing=await api("refresh",{gid:g.id});if(version!==v)return;moduleId=m.id;await refresh();if(missing.length)notice("Showing the local replica. Some members could not be reached.");},"link");
      add(a,"p",m.format+" · "+status(g,m),"meta");}
    if(g.committed){const f=form(fold(view,"Add a note or module"),"",()=>append(g,{kind:"module",format:fmt.value,title:title.value,
      ...(fmt.value==="package"?{reference:ref.value}:{}),
      ...(fmt.value==="markdown"&&cap.value?{capability:cap.value}:{}),
      parents:fmt.value==="markdown"&&cap.value?[g.id,cap.value]:[g.id]}));const title=field(f,"Module name");title.required=true;
      const fmt=field(f,"Format","select");for(const s of ["markdown","chat","package"])add(fmt,"option",s);
      const ref=field(f,"Package URL");const cap=field(f,"Associated group capability","select");add(cap,"option","Group only").value="";
      for(const x of mods.filter(x=>x.format==="capability"&&x.committed))add(cap,"option",x.title).value=x.id;
      cap.parentElement.hidden=!mods.some(x=>x.format==="capability");ref.parentElement.hidden=true;fmt.onchange=()=>{ref.parentElement.hidden=fmt.value!=="package";cap.parentElement.hidden=fmt.value!=="markdown";};
      submit(f,"Propose and sign module");}
    return;}
  const m=mods.find(x=>x.id===moduleId);if(!m)return;button(view,"All modules",()=>{moduleId=null;draw();},"link");add(view,"h2",m.title);
  if(!m.committed){add(view,"p",status(g,m),"badge");return;}
  if(m.format==="package"){add(view,"pre",m.reference);return;}
  const items=g.events.filter(x=>x.module===m.id && x.kind===m.format);
  const byId=new Map(items.map(x=>[x.id,x]));const depths=new Map();
  function depth(x){if(!depths.has(x.id))depths.set(x.id,1+Math.max(0,...x.parents.filter(p=>byId.has(p)).map(p=>depth(byId.get(p)))));return depths.get(x.id);}
  items.sort((a,b)=>depth(a)-depth(b)||a.id.localeCompare(b.id));
  const heads=items.filter(x=>x.committed&&!items.some(y=>y.committed&&y.parents.includes(x.id)));
  const choices=[m,...items.filter(x=>x.committed)];
  const marks=new Map();const doc=m.format==="markdown"||m.format==="capability";
  const pending=doc&&items.some(x=>!x.committed)?fold(view,"Proposed changes awaiting signatures"):view;
  const history=doc&&items.some(x=>x.committed&&!heads.includes(x))?fold(view,"Earlier revisions"):view;
  for(const x of items){const a=add(!x.committed?pending:doc&&!heads.includes(x)?history:view,"article");
    add(a,"p",short(x.id)+" · "+status(g,x)+" · parents "+x.parents.map(short).join(", "),"meta");
    if(doc)markdown(a,x.text);else add(a,"p",x.text,"wrap");}
  let publish;
  const f=form(view,doc?"Write a revision":"Send a message",()=>append(g,{kind:m.format,module:m.id,text:body.value,...(publish?.checked?{publish:true}:{}),
    parents:[...marks].filter(([,e])=>e.checked).map(([id])=>id)}));
  const body=field(f,doc?"Markdown and LaTeX":"Message","textarea");body.required=true;body.maxLength=12000;
  if(doc&&heads.length===1)body.value=heads[0].text;
  if(m.format==="markdown"){
    const option=add(f,"label",undefined,"check");publish=add(option,"input");publish.type="checkbox";publish.checked=true;
    option.append("Publish and seed this revision after unanimous approval");
    const source=fold(f,"Use a project Markdown file");let loaded=false;
    source.ontoggle=async()=>{if(!source.open||loaded)return;
      try{const paths=await api("project-note-list");loaded=true;
        for(const path of paths)button(source,path,async()=>{body.value=await api("project-note",{path});body.dispatchEvent(new Event("input"));source.open=false;},"link");
        if(!paths.length)add(source,"p","No project Markdown files found.","meta");
      }catch(e){notice(e.message);}
    };
  }
  if(doc){const preview=fold(f,"Preview document");const area=add(preview,"div");
    preview.ontoggle=()=>{area.replaceChildren();if(preview.open)markdown(area,body.value);};
    body.oninput=()=>{if(preview.open){area.replaceChildren();markdown(area,body.value);}};}
  const parents=fold(f,"DAG parents");for(const x of choices){const l=add(parents,"label",undefined,"check");const c=add(l,"input");c.type="checkbox";
    c.checked=heads.length?heads.includes(x):x===m;marks.set(x.id,c);l.append(x===m?"Module root":short(x.id));}
  submit(f,doc?"Propose and sign revision":"Send message");
}
function status(g,x){return (x.committed?"Committed":"Pending")+" · "+x.votes+"/"+g.members.length+" signatures";}
async function profilesPage(){
  const current=ws.profile, generation=version;
  add(view,"h1","Profiles");
  const f=form(view,"Your public profile",async()=>{
    await api("publish-profile",{name:name.value.trim(),description:description.value,revision:current?.revision||0});
    await refresh();await loadNames();notice("Signed profile published.");
  });
  const name=field(f,"Display name","input",current?.name||"");name.required=true;name.maxLength=80;
  const description=field(f,"Description","textarea",current?.description||"");description.maxLength=2000;
  submit(f,current?"Publish updated profile":"Publish profile");
  add(view,"h2","Published profiles");const list=add(view,"div");add(list,"p","Searching peers…","meta");
  const result=await api("profiles");if(generation!==version)return;
  list.replaceChildren();
  for(const p of result.items){
    const a=add(list,"article");add(a,"strong",p.name);add(a,"p",p.id,"meta wrap");
    if(p.description)add(a,"p",p.description,"profile-description");
  }
  if(!result.items.length)add(list,"p","No published profiles found.","empty");
  if(result.partial)add(list,"p","Some peers or profiles could not be reached.","meta");
}
function draw(){
  version++;view.replaceChildren();notice("");for(const b of document.querySelectorAll("nav button")){if(b.dataset.tab===tab)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");}
  if(tab==="profiles"){profilesPage().catch(e=>notice(e.message));return;}
  if(tab==="search"){search().catch(e=>notice(e.message));return;}
  const g=ws.groups.find(x=>x.id===groupId);if(g)groupPage(g);else groupList();
}
async function refresh(){ws=await api("workspace");updateBadge(ws);$("#identity").textContent=ws.profile?.name||ws.identity.name;$("#fingerprint").textContent=ws.identity.id;draw();}
$("#refresh").onclick=()=>refresh().catch(e=>notice(e.message));
$("#nav").onclick=e=>{if(!e.target.dataset.tab||!ws)return;tab=e.target.dataset.tab;if(tab==="caps"){groupId=null;moduleId=null;refresh().catch(e=>notice(e.message));}else draw();};
refresh().then(loadNames).catch(e=>notice(e.message));

// Refresh the inbox badge without interrupting a document draft.
setInterval(async()=>{
  if(!ws||document.hidden)return;
  try{
    const next=await api("workspace");updateBadge(next);
    if(tab==="caps"&&groupId&&!moduleId&&!view.querySelector("details[open]")&&!view.contains(document.activeElement)&&JSON.stringify(ws.groups)!==JSON.stringify(next.groups)){ws=next;draw();}
  }catch{/* The next poll retries local connectivity. */}
},7000);
