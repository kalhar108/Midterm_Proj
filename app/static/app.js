'use strict';
let token = '', refreshTimer, busy = false;
const $ = id => document.getElementById(id);
const notice = text => { $('notice').textContent = text; };
const date = value => new Date(value * 1000).toLocaleString();
async function api(path, method = 'GET', data) {
  const response = await fetch('/api/' + path, {method, headers: {
    Authorization: 'Bearer ' + token, ...(data ? {'Content-Type': 'application/json'} : {})
  }, body: data ? JSON.stringify(data) : undefined});
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw Error(typeof error.detail === 'string' ? error.detail : `Request failed (${response.status})`);
  }
  return response;
}
function text(tag, content, className) {
  const el = document.createElement(tag); el.textContent = content;
  if (className) el.className = className;
  return el;
}
function button(label, action, style) {
  const el = text('button', label, style);
  el.type = 'button';
  el.onclick = async () => {
    el.disabled = true;
    try { await action(); await refresh(); notice('Saved.'); }
    catch (error) { notice(error.message); }
    finally { el.disabled = false; }
  };
  return el;
}
function list(id, rows, render) {
  const container = $(id); container.replaceChildren();
  if (!rows.length) container.append(text('p', 'Nothing here yet.', 'empty'));
  for (const row of rows) {
    const item = text('div', '', 'item'); render(item, row); container.append(item);
  }
}
async function refresh() {
  if (!token || busy) return;
  busy = true;
  try {
    const state = await (await api('state')).json();
    $('status').textContent = Date.now()/1000 - state.heartbeat < 150 ? '● Worker online' : 'Worker unavailable';
    $('mode').textContent = state.mode === 'demo' ? 'DEMO · deterministic / no API key' : 'CLAUDE · live SDK';
    $('queued').textContent = state.jobs.filter(j => ['queued','running'].includes(j.status)).length;
    $('pending').textContent = state.actions.filter(a => a.status === 'pending').length;
    $('delivered').textContent = state.outbox.length;
    list('jobs-list', state.jobs, (el,j) => {
      el.append(text('span', `#${j.id} · ${j.status} · ${j.source} · attempt ${j.attempts}`, 'badge'), text('p',j.text));
      if(j.result) el.append(text('pre',j.result));
      if(j.error) el.append(text('p',j.error));
      if(j.status==='failed') el.append(button('Retry',()=>api(`jobs/${j.id}/retry`,'POST')));
    });
    list('timers-list',state.timers,(el,t)=>{
      el.append(text('p',t.text),text('span',`${t.enabled ? 'Next: '+date(t.due) : 'Inactive'} · ${t.interval ? 'Every '+t.interval+'s' : 'One-time'}`,'muted'));
      if(t.enabled) el.append(button('Cancel',()=>api(`timers/${t.id}`,'DELETE'),'secondary'));
    });
    list('memory-list',state.memory,(el,m)=>{
      el.append(text('span',m.key,'item-title'),text('p',m.value),button('Forget',()=>api('memory/'+encodeURIComponent(m.key),'DELETE'),'secondary'));
    });
    list('actions-list',state.actions,(el,a)=>{
      const payload=JSON.parse(a.payload);
      el.append(text('span',`#${a.id} · ${a.kind} · ${a.status} · job #${a.job_id}`,'badge'));
      if(a.kind==='artifact') el.append(text('h3',payload.name),text('pre',payload.content));
      else el.append(text('p',payload.body));
      if(a.status==='pending') {
        el.append(button('Approve',()=>api(`actions/${a.id}/decision`,'POST',{decision:'approve'})),button('Deny',()=>api(`actions/${a.id}/decision`,'POST',{decision:'deny'}),'danger'));
      }
    });
    list('outbox-list',state.outbox,(el,o)=>{
      el.append(text('p',o.body),text('span',date(o.created),'muted'));
      el.append(o.acknowledged ? text('p','✓ Acknowledged','muted') : button('Acknowledge',()=>api(`outbox/${o.id}/ack`,'POST'),'secondary'));
    });
    list('artifacts-list',state.artifacts,(el,a)=>{
      el.append(text('span',a.name,'item-title'),button('Download',async()=>{
        const blob=await (await api(`artifacts/${a.id}`)).blob();
        const url=URL.createObjectURL(blob), link=document.createElement('a');
        link.href=url;link.download=a.name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      }));
    });
    list('audit-list',state.audit,(el,a)=>el.append(text('span',a.event,'item-title'),text('p',`${date(a.created)}\n${a.details}`,'muted')));
  } catch(error) { $('status').textContent='Disconnected'; notice(error.message); }
  finally { busy=false; }
}
$('connect').onclick=()=>{token=$('token').value;clearInterval(refreshTimer);refresh();refreshTimer=setInterval(refresh,2000);};
$('disconnect').onclick=()=>{token='';$('token').value='';clearInterval(refreshTimer);location.reload();};
function form(id, action) {
  $(id).onsubmit=async event=>{
    event.preventDefault();
    if(!token) return notice('Connect with your APP_TOKEN first.');
    const submit=$(id).querySelector('button');submit.disabled=true;
    try {await action();notice('Saved.');await refresh();}
    catch(error){notice(error.message);}
    finally{submit.disabled=false;}
  };
}
form('inbox-form',async()=>{await api('inbox','POST',{text:$('message').value,idempotency_key:crypto.randomUUID()});$('message').value='';});
form('timer-form',()=>api('timers','POST',{text:$('timer-text').value,delay_seconds:Number($('delay').value),interval_seconds:$('interval').value ? Number($('interval').value) : null}));
form('memory-form',async()=>{await api('memory','PUT',{key:$('memory-key').value,value:$('memory-value').value});$('memory-key').value='';$('memory-value').value='';});
