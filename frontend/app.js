let runId = null, cursor = 0, selectedCompany = null;
const $ = (id) => document.getElementById(id);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]));
async function get(path){const response=await fetch(path); if(!response.ok) throw new Error(`${response.status} ${path}`); return response.json();}
function statusClass(status){return String(status||'').toLowerCase();}
async function refresh(){
  try{
    const runs=await get('/api/v1/runs'); if(!runs.length) return;
    const run=runs[0]; runId=run.id; $('period').textContent=run.period; $('scenario').textContent=run.scenario; $('runStatus').textContent=run.status; $('runStatus').className=`pill ${statusClass(run.status)}`;
    const [agents,companies,findings,notes]=await Promise.all([get(`/api/v1/runs/${runId}/agents`),get('/api/v1/companies'),get(`/api/v1/runs/${runId}/findings`),get('/api/v1/notifications')]);
    $('agentCount').textContent=`${agents.length}/10`; $('findingCount').textContent=findings.length;
    $('agents').innerHTML=agents.map(a=>`<div class="agent"><i class="dot ${a.status==='BLOCKED'?'bad':a.status==='DEGRADED'?'warn':''}"></i><div><strong>${esc(a.agent_name)}</strong><small>${esc(a.company_id||'Portfolio')} · ${esc(a.rationale||'')}</small></div><span class="status ${statusClass(a.status)}">${esc(a.status)}</span></div>`).join('');
    $('companies').innerHTML=companies.map(c=>`<div class="company" data-company="${esc(c.company_id)}"><div><strong>${esc(c.name)}</strong><small>${c.finding_count} findings · ${c.blocking_count} blocking</small></div><span class="status ${statusClass(c.status)}">${esc(c.status)}</span></div>`).join('');
    document.querySelectorAll('[data-company]').forEach(el=>el.onclick=()=>{selectedCompany=el.dataset.company; $('companySelect').value=selectedCompany; loadCompany(findings)});
    const select=$('companySelect'); if(!select.options.length){select.innerHTML=companies.map(c=>`<option value="${esc(c.company_id)}">${esc(c.name)}</option>`).join(''); selectedCompany=companies[0]?.company_id; select.value=selectedCompany; select.onchange=()=>{selectedCompany=select.value;loadCompany(findings)}}
    loadCompany(findings);
    $('findings').innerHTML=findings.slice(0,30).map(f=>`<div class="finding ${statusClass(f.severity)}"><strong>${esc(f.title)}</strong><p>${esc(f.explanation)}</p><code>${esc(f.agent_name)} · ${esc(f.rule_id)} · evidence ${esc((f.evidence_ids||[]).join(', '))}</code></div>`).join('')||'<p class="muted">No findings persisted.</p>';
    $('notifications').innerHTML=notes.map(n=>`<div class="notification"><strong>${esc(n.subject)}</strong><span>${esc(n.status)} · ${esc(n.recipient)}</span></div>`).join('')||'<p class="muted">No notifications captured.</p>';
    const events=await get(`/api/v1/runs/${runId}/events?after_id=${cursor}&limit=100`); if(events.length){cursor=events[events.length-1].id; $('events').innerHTML=events.slice(-100).reverse().map(e=>`<div class="event"><b>${esc(e.event_type)}</b> ${esc(JSON.stringify(e.payload))}<span class="muted"> · ${esc(e.created_at)}</span></div>`).join('')+$('events').innerHTML}
  }catch(error){$('runStatus').textContent='API unavailable';$('runStatus').className='pill blocked';console.error(error)}
}
async function loadCompany(findings){if(!selectedCompany||!runId)return; try{const data=await get(`/api/v1/runs/${runId}/companies/${selectedCompany}/financials`); $('financials').innerHTML=`<table><thead><tr><th>Account</th><th>Type</th><th>Debit</th><th>Credit</th><th>Balance</th></tr></thead><tbody>${data.lines.map(r=>`<tr><td>${esc(r.account_code)} · ${esc(r.account_name)}</td><td>${esc(r.account_type)}</td><td>${esc(r.debit)}</td><td>${esc(r.credit)}</td><td>${esc(r.balance)}</td></tr>`).join('')}</tbody></table>`}catch(e){$('financials').innerHTML='<p class="muted">Financial drilldown unavailable.</p>'}}
refresh(); setInterval(refresh,2500);
