"""Darstellung und statische Web-Ressourcen; keine Datenbank beim Import."""

CSS='''*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#203449;font:16px system-ui,sans-serif}header{background:#17365d;color:white;padding:18px}header div,main,nav{max-width:900px;margin:auto}header small{color:#dbeafe}nav{display:flex;flex-wrap:wrap;gap:8px;padding:12px}nav a{padding:10px 12px;background:white;border-radius:8px;color:#17365d;text-decoration:none}nav a.active{background:#17365d;color:white}main{padding:16px}section{background:white;border:1px solid #dce5ef;border-radius:14px;padding:20px;margin-bottom:16px}h1{font-size:24px;margin:0 0 12px}h2{font-size:18px}p{line-height:1.55}label{display:block;margin:12px 0 5px}input,button,select{font:inherit;min-height:44px;border-radius:8px;padding:10px;border:1px solid #aebdcb}input{width:100%}button{background:#17365d;color:white;cursor:pointer}form.logout{display:inline}footer{text-align:center;color:#536579;padding:20px}.muted{color:#536579}.error{color:#9e2525}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:12px}.tile{background:#e8f1fc;padding:14px;border-radius:10px}.tile strong{display:block;font-size:23px}'''
CSS += """a.button{display:inline-flex;align-items:center;min-height:44px;padding:10px;border:1px solid #aebdcb;border-radius:8px;background:#17365d;color:white;text-decoration:none;vertical-align:middle}a.button:focus-visible,button:focus-visible{outline:2px solid #3978b9;outline-offset:2px}.pdf-actions{display:flex;flex-wrap:wrap;gap:8px}"""
CSS += 'body{padding-left:env(safe-area-inset-left);padding-right:env(safe-area-inset-right);padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)}'
CSS += '.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:10px;text-align:right;white-space:nowrap;border-bottom:1px solid #dce5ef}th{background:#17365d;color:white}td:first-child,th:first-child{text-align:left}tr:nth-child(even){background:#e8f1fc}'
CSS += """.day{display:grid;grid-template-columns:1.3fr 1.5fr 1fr 1fr 1fr auto;gap:8px;align-items:end;padding:10px 0;border-bottom:1px solid #dce5ef}.day label{font-size:12px;margin:0 0 4px}.day input,.day select{width:100%;min-width:0;background:#e8f1fc;color:#17365d}.day button{padding:8px}.day.weekend{background:#e2e8f0}.day.holiday{background:#fce4d6}.day strong{display:block}.day small{display:block}.day .dayname{align-self:center}.months{display:flex;flex-wrap:wrap;gap:7px}.months a,.yearnav a{color:#17365d;background:#e8f1fc;padding:8px;border-radius:6px;text-decoration:none}.yearnav{display:flex;gap:12px;align-items:center;margin-bottom:12px}.notice{background:#e2f3e8;padding:10px;border-radius:8px}.day.today{outline:2px solid #3978b9;outline-offset:-2px}@media(max-width:600px){main{padding:9px}section{padding:12px}.day{grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;padding:10px 5px}.day .dayname{grid-column:span 2}.day button{grid-column:3;grid-row:1}.day .lfz{grid-column:span 3}.day input,.day select{padding:7px}nav{gap:5px;padding:8px}nav a{padding:9px}.day label{font-size:13px}}"""
CSS += '.au-group>details>summary{font-size:1.12rem;overflow-wrap:anywhere;padding:4px 0}.au-group>details[open]>summary{border-bottom:1px solid #dce5ef;padding-bottom:12px;margin-bottom:12px}'
CSS += '.au-suggestions{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 10px}.au-suggestions[hidden]{display:none}.au-suggestion{min-height:38px;padding:7px 11px;background:#e8f1fc;color:#17365d;border:1px solid #9db5ce;border-radius:8px;font-size:14px}.au-suggestion:focus{outline:2px solid #3978b9;outline-offset:2px}'
CSS += 'summary{font-weight:700;cursor:pointer;padding:8px 0}.warning{background:#fce4d6;color:#982323;padding:12px;border-radius:8px}.planning input[type=checkbox]{width:auto;min-height:0}.planning label{line-height:1.6}'
CSS += '.net-hero{display:flex;flex-direction:column;gap:6px;background:#e8f1fc;border:1px solid #dce5ef;border-radius:10px;padding:18px;margin:12px 0;color:#17365d}.net-hero strong{font-size:clamp(24px,6vw,36px);overflow-wrap:anywhere}.net-hero small{font-size:13px}.net-hero span{font-weight:600}'
CSS += '.monthselect{display:flex;gap:6px;flex:1;min-width:0}.monthselect select{flex:1;min-width:0}.yearnav{flex-wrap:wrap}'
CSS += ".day{grid-template-columns:1.4fr 1.4fr 1fr auto}.day-options{grid-column:1/-1}.day-options-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr));gap:8px}.day-options-fields .ot-editor,.day-options-fields .holiday-allocation{grid-column:1/-1}@media(max-width:600px){.day{grid-template-columns:repeat(3,minmax(0,1fr))}.day .day-options .lfz{grid-column:auto}}"
CSS += ".day-row{margin:4px 0;border-radius:8px}.day-summary{display:grid;grid-template-columns:minmax(5em,1fr) minmax(0,1.4fr) minmax(3em,auto) minmax(5em,auto) 1em;align-items:center;gap:4px 8px;cursor:pointer;min-height:44px;padding:8px;list-style:none}.day-summary::-webkit-details-marker{display:none}.day-summary::after{content:'›';grid-column:5;grid-row:1}.day-row[open]>.day-summary::after{transform:rotate(90deg)}.day-summary:focus-visible{outline:2px solid #3978b9;outline-offset:1px}.day-hours,.day-badge{text-align:right}.day-badge,.day-special{font-size:.85em}.day-special{grid-column:1/5}.day-row>.day{padding:8px;grid-template-columns:1fr 1fr auto}.day-row .dayname{grid-column:1/-1;margin:0}.day-row .entry-save{grid-column:auto;grid-row:auto}.day-row.today{outline:2px solid #3978b9;outline-offset:-2px}@media(max-width:420px){.day-summary{grid-template-columns:minmax(4em,auto) minmax(0,1fr) minmax(2.5em,auto) minmax(4.5em,auto) .6em;gap:3px 4px;font-size:.88em;padding:7px}.day-row>.day{grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto}.day-row>.day input,.day-row>.day select{min-width:0}}"
CSS += '.weekhead{display:flex;align-items:center;justify-content:space-between;gap:8px;background:#e8f1fc;border:1px solid #dce5ef;border-radius:8px;padding:10px;margin:14px 0 5px;color:#17365d}.weekhead small{display:block}.weekhead a{background:#17365d;color:white;text-decoration:none;padding:10px;border-radius:8px;min-height:44px;display:flex;align-items:center;font-size:14px}'
CSS += '.day .holiday-allocation{grid-column:1/-1}.day .holiday-allocation label{font-size:14px;display:flex;align-items:center;gap:8px;min-height:44px}.day .holiday-allocation input{width:20px;min-height:20px;flex-shrink:0}'
STATUS_STYLE={'':('work','Arbeit','transparent'),'U':('vac','Urlaub','#FFA726'),'K':('sick','Krank','#4285D9'),'F':('fest','Feiertag','#EF5350'),'X':('free','Frei / Wochenende','#B0BEC5'),'A':('doctor','Arztbesuch','#81D4FA'),'SW':('sw','Saisonkurzarbeit','#FDD835'),'KK':('child','Kinderkrankenschein','#F48FB1'),'unpaid':('unpaid','Unbezahlter Urlaub','#A51D2D')}
CSS += ''.join(f'.status-{key},.day.status-{key},.calendar-cell.status-{key},.legend.status-{key},td.status-{key},th.status-{key}{{background:{color};color:{"#ffffff" if key=="unpaid" else "#17212b"}}}' for key,label,color in STATUS_STYLE.values())
CSS += """.day{padding:10px 6px;border-radius:6px;margin-bottom:3px}.day input,.day select{background:#fff;color:#17212b}.weekhead{background:#254f80;color:white;border-color:#254f80}.weekhead a{background:white;color:#17365d}.day.today,.calendar-cell.today{outline:3px solid #17365d;outline-offset:-3px}.calendar{display:grid;grid-template-columns:30px repeat(7,minmax(0,1fr));gap:4px;align-items:stretch}.calendar-head,.calendar-kw{text-align:center;align-content:center;font-size:12px;font-weight:700}.calendar-cell{min-width:0;min-height:66px;border-radius:7px;padding:5px;text-align:center;display:flex;flex-direction:column;justify-content:center;align-items:center}.calendar-cell strong{font-size:19px}.calendar-cell small{font-size:11px}.calendar-cell.school{border-bottom:5px solid #3949ab}.calendar-empty{background:#f1f5f9;border-radius:7px}.calendar-legend{display:flex;flex-wrap:wrap;gap:7px;margin:16px 0}.legend{padding:5px 9px;border-radius:6px;font-size:13px;font-weight:600}.warning{background:#ffccbc;color:#751b1b}.error,td.error{color:#9e2525;font-weight:700}.notice{background:#a5d6a7;color:#17212b}.tile{background:#c5ddf6}.scroll tr:nth-child(even){background:#dce9f8}@media(max-width:600px){.calendar{grid-template-columns:22px repeat(7,minmax(0,1fr));gap:2px}.calendar-cell{padding:3px 1px;min-height:55px}.calendar-cell small{font-size:10px}.calendar-cell strong{font-size:16px}.calendar-head,.calendar-kw{font-size:11px}}"""
CSS += '.calendar-cell.status-work,.legend.status-work{background:transparent;border:1px solid #dce5ef}.day.status-work{background:transparent}.scroll th.status-work{background:#17365d;color:white}.scroll td.status-work{background:transparent}.status-unpaid.error,td.status-unpaid.error{color:white}.tile.status-unpaid{color:#000}'
CSS += '.save-dialog{width:min(94vw,560px);max-height:85vh;overflow:auto;border:1px solid #aebdcb;border-radius:14px;padding:12px;background:white;color:#203449}.save-dialog::backdrop{background:#0007}.save-dialog section{margin:0 0 8px;padding:12px}.save-toast{position:fixed;bottom:calc(16px + env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);z-index:9999;background:#216b3a;color:white;padding:12px 18px;border-radius:10px;max-width:90vw;box-shadow:0 2px 10px #0004}.save-toast.failed{background:#9e2525}.save-toast[hidden]{display:none}'
SAVE_JS = '\n(() => {\n  const main = document.querySelector(\'main\');\n  if (!main || !main.querySelector(\'form.day\')) return;\n  const dialog = document.createElement(\'dialog\');\n  dialog.className = \'save-dialog\';\n  const content = document.createElement(\'div\');\n  const close = document.createElement(\'button\');\n  close.type = \'button\'; close.textContent = \'Schließen\';\n  dialog.append(content, close); document.body.append(dialog);\n  const toast = document.createElement(\'div\');\n  toast.className = \'save-toast\'; toast.hidden = true;\n  toast.setAttribute(\'role\',\'status\'); document.body.append(toast);\n  let busy = false, timer, context = null;\n  function message(text, error=false, links=[]) {\n    clearTimeout(timer); toast.replaceChildren(document.createTextNode(text));\n    for (const link of links) { const a=document.createElement("a"); a.href=link.href; a.textContent=link.text; toast.append(document.createTextNode(" "),a); }\n    toast.classList.toggle("failed",error);\n    toast.hidden=false; timer=setTimeout(()=>toast.hidden=true,error?(links.length?12000:6500):2300);\n  }\n  function cancel() { if (!busy) { dialog.close(); context=null; } }\n  close.addEventListener(\'click\',cancel);\n  dialog.addEventListener(\'cancel\',e=>{e.preventDefault();cancel();});\n  function show(doc) {\n    const section=doc.querySelector(\'main section\');\n    if (!section) throw new Error(\'Unerwartete Serverantwort.\');\n    content.replaceChildren(document.importNode(section,true));\n    if (!dialog.open) dialog.showModal();\n    document.dispatchEvent(new Event(\'sm-overtime-refresh\'));\n  }\n  async function load(url, options={}) {\n    const response=await fetch(url,{credentials:\'same-origin\',cache:\'no-store\',...options});\n    const doc=new DOMParser().parseFromString(await response.text(),\'text/html\');\n    if (new URL(response.url).pathname===\'/login\') throw new Error(\'Anmeldung abgelaufen. Bitte erneut anmelden.\');\n    if (!response.ok) {\n      const error = new Error(doc.querySelector("main p")?.textContent || doc.body.textContent || "Speichern fehlgeschlagen.");\n      error.links = [...doc.querySelectorAll("main a")].filter(a => (a.getAttribute("href") || "").startsWith("/au?opened=")).map(a => ({href:a.getAttribute("href"),text:a.textContent}));\n      throw error;\n    }\n    return doc;\n  }\n  function openFragment() {\n    const hash = location.hash.slice(1);\n    if (!/^(?:d|ot-|row-)\\d{4}-\\d{2}-\\d{2}$/.test(hash)) return;\n    const target = document.getElementById(hash);\n    const day = target?.closest(\'.day-row\');\n    if (!day) return;\n    day.open = true;\n    if (hash.startsWith(\'ot-\')) {\n      const extras = target.closest(\'.day-options\');\n      if (extras) extras.open = true;\n    }\n    requestAnimationFrame(() => day.scrollIntoView({block:\'start\'}));\n  }\n  openFragment();\n  window.addEventListener(\'hashchange\',openFragment);\n  function refresh(doc, ids) {\n    const anchor = [...main.querySelectorAll(\'.day-row\')].find(x=>x.getBoundingClientRect().bottom>0);\n    const top=anchor?.getBoundingClientRect().top;\n    for (const row of main.querySelectorAll(\'form.day\')) {\n      const freshEditor=doc.getElementById(row.id);\n      if (!freshEditor) continue;\n      const day=row.closest(\'.day-row\'), fresh=freshEditor.closest(\'.day-row\');\n      if (!day || !fresh) continue;\n      if (ids.has(row.id)) {\n        const focused=row.contains(document.activeElement);\n        const replacement=document.importNode(fresh,true);\n        replacement.open=day.open;\n        replacement.querySelector(\'.day-options\').open=row.querySelector(\'.day-options\').open;\n        day.replaceWith(replacement);\n        if (focused) replacement.querySelector(\'.entry-save\').focus({preventScroll:true});\n      } else {\n        row.className=freshEditor.className;\n        day.className=fresh.className;\n        for (const selector of [\'.day-summary\',\'.dayname\']) {\n          const current=day.querySelector(selector);\n          const focused=current===document.activeElement;\n          const updated=document.importNode(fresh.querySelector(selector),true);\n          current.replaceWith(updated);\n          if (focused) updated.focus({preventScroll:true});\n        }\n      }\n    }\n    document.dispatchEvent(new Event(\'sm-overtime-refresh\'));\n    const section=main.querySelector(\'section\'), old=section.querySelector(\'.warning\'), next=doc.querySelector(\'main section .warning\');\n    if(old && next) old.replaceWith(document.importNode(next,true));\n    else if(old) old.remove(); else if(next) section.append(document.importNode(next,true));\n    if(anchor && top!==undefined) window.scrollBy(0,(document.getElementById(anchor.id)||anchor).getBoundingClientRect().top-top);\n  }\n  async function submit(form) {\n    if(busy) return;\n    const action=new URL(form.action,location.href).pathname;\n    const data=new FormData(form);\n    const ids=new Set(action===\'/tag\'?[\'d\'+data.get(\'day\')]:data.getAll(\'days\').map(d=>\'d\'+d));\n    if(!context) context={ids}; else context.ids=ids;\n    busy=true;\n    const buttons=[...form.querySelectorAll(\'button\')]; buttons.forEach(b=>b.disabled=true);\n    try {\n      const doc=await load(action,{method:\'POST\',body:new URLSearchParams(data)});\n      if(doc.querySelector(\'form.day\')) {\n        if(dialog.open) dialog.close();\n        refresh(doc,context.ids); context=null; message(\'Gespeichert\');\n      } else if(doc.querySelector(\'main form[action="/tag"],main form[action="/woche"]\')) {\n        show(doc);\n      } else throw new Error(\'Speicherstatus nicht eindeutig. Bitte Einträge prüfen.\');\n    } catch(e) {message(e.message||"Speichern fehlgeschlagen.",true,e.links||[]); if(!dialog.open) context=null;}\n    finally {busy=false;buttons.forEach(b=>b.disabled=false);}\n  }\n  const zeroCodes = new Set([\'U\',\'K\',\'F\',\'X\',\'KK\']);\n  document.addEventListener(\'change\', e => {\n    const select = e.target;\n    if (!(select instanceof HTMLSelectElement) || select.name !== \'code\') return;\n    const form = select.form;\n    if (!form) return;\n    const hours = form.elements.namedItem(\'hours\');\n    if (!hours) return;\n    if (form.matches(\'form.day\')) {\n      hours.value = zeroCodes.has(select.value) ? \'0\' : hours.dataset.default;\n      hours.dispatchEvent(new Event(\'input\',{bubbles:true}));\n    } else if (new URL(form.action, location.href).pathname === \'/woche\') {\n      hours.value = zeroCodes.has(select.value) ? \'0\' : \'\';\n    }\n  });\n  document.addEventListener(\'submit\',e=>{\n    const form=e.target;\n    if(!(form instanceof HTMLFormElement)||![\'/tag\',\'/woche\'].includes(new URL(form.action,location.href).pathname)) return;\n    e.preventDefault(); submit(form);\n  });\n  document.addEventListener(\'click\',async e=>{\n    const link=e.target.closest(\'a\'); if(!link) return;\n    const url=new URL(link.href,location.href);\n    if(dialog.contains(link) && url.pathname!==\'/woche\') {e.preventDefault();cancel();return;}\n    if(url.pathname!==\'/woche\'||url.origin!==location.origin) return;\n    e.preventDefault(); if(busy)return; busy=true;\n    try {show(await load(url));} catch(e){message(e.message,true);} finally{busy=false;}\n  });\n})();\n'
SAVE_JS += "\ndocument.addEventListener('invalid', event => { for (let node = event.target.parentElement; node; node = node.parentElement) { if (node instanceof HTMLDetailsElement) node.open = true; } }, true);"
SETTINGS_JS = "(() => {\n  const root = document.querySelector('main'); if (!root || root.querySelector('h1')?.textContent.trim() !== 'Einstellungen') return;\n  const key = 'sm-settings-view-v1';\n  const sections = () => [...root.querySelectorAll('details')];\n  const name = d => [...(function*(x){while(x){yield x.querySelector(':scope > summary')?.textContent.trim() || ''; x=x.parentElement.closest('details');}})(d)].reverse().join(' / ');\n  function restore(){\n    let state; try {state=JSON.parse(sessionStorage.getItem(key)||'null');sessionStorage.removeItem(key);} catch(e){}\n    if(state){const open=new Set(state.open);sections().forEach(d=>d.open=open.has(name(d)));requestAnimationFrame(()=>requestAnimationFrame(()=>window.scrollTo(0,state.y)));}\n    const url=new URL(location.href);\n    if(url.searchParams.get('saved')==='1'){\n      url.searchParams.delete('saved');history.replaceState(null,'',url);\n      const toast=document.createElement('div');toast.className='save-toast';toast.setAttribute('role','status');toast.textContent='Gespeichert';document.body.append(toast);setTimeout(()=>toast.remove(),2300);\n    }\n  }\n  root.addEventListener('submit',e=>{\n    const form=e.target;if(!(form instanceof HTMLFormElement)||form.method.toLowerCase()!=='post')return;\n    try {sessionStorage.setItem(key,JSON.stringify({open:sections().filter(d=>d.open).map(name),y:window.scrollY}));} catch(e){}\n  });\n  restore();\n})();"
MONTH_JS = "document.addEventListener('change', event => { const select = event.target; if (!(select instanceof HTMLSelectElement) || !select.matches('form.monthselect select')) return; const form = select.form; if (form && form.method.toLowerCase() === 'get') form.requestSubmit(); });"
SAVE_JS += r"""
;(() => {
  const status = document.getElementById('week-status');
  const hours = document.getElementById('week-hours');
  const hint = document.getElementById('week-hint');
  if (!status || !hours || !hint) return;
  const noHours = new Set(status.dataset.noHours.split(','));
  function update() {
    const blocked = noHours.has(status.value);
    const conflict = blocked && hours.value.trim() !== '';
    hours.disabled = blocked && !conflict;
    hint.hidden = !blocked;
    hint.className = conflict ? 'warning' : 'muted';
    hint.textContent = conflict
      ? 'Für diesen Status sind keine Arbeitsstunden möglich. Stunden löschen oder den Status ändern.'
      : 'Für diesen Status werden keine Arbeitsstunden erfasst.';
    hours.setCustomValidity(conflict ? hint.textContent : '');
  }
  status.addEventListener('change', update);
  hours.addEventListener('input', update);
  window.addEventListener('pageshow', update);
  update();
})();"""
PDF_SHARE_JS = r"""(() => {
  const button = document.getElementById('pdf-share');
  const status = document.getElementById('pdf-share-status');
  if (!button || !status || !navigator.share || !navigator.canShare) return;
  let data;
  try {
    const binary = atob(button.dataset.pdfBase64);
    const bytes = Uint8Array.from(binary, ch => ch.charCodeAt(0));
    const file = new File([bytes], button.dataset.filename, {type: 'application/pdf'});
    data = {files: [file], title: 'Stundenbericht'};
    if (!navigator.canShare(data)) return;
  } catch {
    return;
  }
  button.hidden = false;
  button.addEventListener('click', async () => {
    try {
      await navigator.share(data);
      status.textContent = 'Teilen abgeschlossen.';
    } catch (error) {
      status.textContent = error.name === 'AbortError'
        ? 'Teilen abgebrochen. Die PDF kann weiterhin heruntergeladen werden.'
        : 'Teilen nicht möglich. Bitte „PDF herunterladen“ wählen.';
    }
  });
})();"""
PWA_ICONS = {180: 'iVBORw0KGgoAAAANSUhEUgAAALQAAAC0CAIAAACyr5FlAAAERklEQVR4nO3dMW4bVxSGUTpwkxVYO/AOrD0ESJ/G7oLUXkHgFbgO0qVyHyB70BKyA+8grQsCNGPxH1LizH3vmudUskyMxo+fL4czI+nFqzdvd3DKD6N3gHmJg0gcROIgEgeROIjEQSQOInEQiYNIHETiIBIHkTiIxEEkDiJxEImDSBxE4iASB5E4iMRBJA4icRCJg0gcROIgEgfRy9E78EyfH/46fHx3/27gnixosZMLWk6O40V//MdJtNjJZf3iOLnKsy19i508q1kcC+s7z9K32MlLNIuDSuIgEgeROIjEQTT4JNjPv/8x7dY28tSd/PvDbxvtyVnD4mjxRM5gv1BDEhkQhyyeYUgi1cccyrhG8eo5ICUqjcPYuF7lGpocRHVxGBtrKVtJk4NIHETN4vj1n/+e8VfFWuzkJZrFsQvrO9uit9jJs/rFsXu0ynMueoudXNb17vMWa91iJxe0nBzUEAeROIjEQSQOInEQiYOoLo4/f/qx7Gt938pW0uQgKo3D8Lhe5RqaHETVcRge1yhevQEX3vb/wu4XpYoN+U817KqsRC40cNYOvmTvVWZmDkiJxEEkDiJxEImDSBxE4iASB5E4iMRB1OM73i78ZSVnf+z8bNuZXIPJcfmvsVl+5GzbmV+DOBhFHETiIBIHkTiIxEEkDqIGcVx+Kmn5kbNtZ34vXr15W/OVuq/UVGpOrzWYHIwiDiJxEImDSBxE4iASB5E4iMRB5B7SkduZXIPJMdu9n+4hBXGQiYNIHETiIBIHkTiIxEHUII7Zbgx2g/H6uq/UVNxgzGDiIBIHkTiIxEHU42af2/Lp9enP//Jv7X6IYx6piccPqKrEy8oEPr0+X8b/H//5/cNme/OVOEZ7UhZHCvro8bIy243B62znuVl83f77h91ud/fx/srtJA0mx2w3Bq+znavLONhuhDSI4zu0Xhl7G/UhDiJxlFt7bOxtMTzEUevqMhYOP1fvQxyd7Mu4+3i/3TuUY+IodN3Y+CaIk4msOzzE0djW58EaxDHbvZ9D7iHdekic5B7SKle8ppw8wliIY60jkgaT48Y9tYwViaOfmjJ24phEeiEYcqhxII7xDmcvTn7+WGUZO3EMd1xA+ngUcQz2zTBIU+TxIwvUxdH9p6dt52Qfy4+pYXJUWbwrePm5f1IZK74elcZheCwYMhuWmRwTOdnHwGiq47jp4XHB95scUth/8NQy1n2PU3dt5djtXmfZ5jawg3XjGPOycrvzY8tvVlv91MiYyXFwoyNkg/mxxUmzwQekd/fvbneKTG/w5LhZ674H2ehcu7eyY6z4dG53FcbkGOyaEbL1xTmTY7BnP8EFl21NjllcPkLKruaLYzqpkvo7PMRB5JiDSBxE4iASB5E4iMRBJA4icRCJg0gcROIgEgeROIjEQSQOInEQiYNIHETiIBIHkTiIxEEkDiJxEImDSBxE4iASB9EXcPxDR0HEYdQAAAAASUVORK5CYII=', 192: 'iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAIAAADdvvtQAAAEoUlEQVR4nO3dvY0bRxyHYcpw4gqkDtSBrgcDzp3ImeFYFRiuQLHhzJFyA+7hSnAH6sCpghXuqCO5XPK3szN/8nmik44gR7uvZpf7Qb56/e79Dq71Xe8BUJuAiAiIiICICIiIgIgIiIiAiAiIiICICIiIgIgIiIiAiAiIiICICIiIgIgIiIiAiAiIiICICIiIgIgIiIiAiAiIiICICIiIgIgIiMj3vQewgs+Pfz/9/Obhl44jWajcgGeUn4H2V8bhHwdUbsDzagd0dOmPvErKDfiswgHNLPcxV0m5AS9ROCBGICAiAiIiICICIiIgIqMcif7p9z8Hf8LWrhjwP3/81mIkF+kfULk1PY5p0fXNqGdA0llF34y67QOpZ129lqedaCJ9AjL9tNBlqZqBiHQIyPTTzvbL1gxEREBECgf067//X/GrjsoNeInCAe1OLPeRV0a5AZ9VO6DdwdIff2WUG/C8/ufCcuXWQbkBzyg/A9GXgIgIiIiAiAiIiICICIiIgIh0COivH3/Y/kXvxPbL1gxEpE9AJqEWuixVMxCRbgGZhNbVa3n2PBs//Ztv6dR0F33/K/a/nENGVxthFu8f0GSEZcEV7EQTERARAREREBEBEREQEQERERARAREREBEBERnlXNhyC78jcsk3cC3/uskVn63uV4MdVWwGWr7Kzz7yoi8rXfHZqn9J6gvFAmI0AiIiICICIiIgIgIiIiAiAiJSLKDlh3HPPvKiI8IrPtuNHYl+9frd+41f8saW4Gg2PtJdbAZiNAIiIiAiAiIiICICIiIgIgIiIiAiAiLiroxF3JVxSrEZyF0ZoykWEKMREBEBEREQEQERERARAREREJFiAbkrYzTuyrg17sqgEgERERARAREREBEBEal3ReJd+/T2+N///N+243gmoApOdXP4gM1Lsgkb26e35+v59vGfPzw2G80RZqBRXdTNt6aG3nx8WG80J9UL6C7uygjqeX6hD48bNFRsE3YXd2WsUc9kg81ZsYBu33r1TFo3JKCRrF3PpGlDAhpGm3om7RoS0E3Z5p3XPgGNYY3pZ6rnzceHoxk1moQEdCNeRHMqo9UJaABb7Tu3mISKBeSi+qMOJ5vNTmjUOxK94gpYd132ullg+x3nfcVmoBuUbb8u3V9efWYSUGFbvts6RUBDu3TztHE9OwGN7Om4zsxv921fz05Aw9rv47CVvjvO+wQ0qBfTyXxPh4/fjIDGdbShoerZdQnoxj7ntqmZeejUYzZmBurt3H0U831cWs/qO08CKqDvHDOvT0C2Ypc62tAIYXWbgTT0bNndgE+5TD9cUU+LN/8dPqFsn08r+6rl9axPWgTUeR/IPPRV+1uSGx177L8TraHS+ge009Ck5STU7tRH532gQ/e+V9RgZ6jpibPhAmLdN+etT7sOsQlj34qr3Icr3KlVVvw2l3zYhA3tus3ZllcLCaiA5Rltf6GZgCo5VVLHCxQFRMRONBEBEREQEQERERARAREREBEBEREQEQERERARAREREBEBEREQEQERERARAREREBEBEREQEQERERARAREREBEBEREQEQERERARARH5AmiJUmAKIQSDAAAAAElFTkSuQmCC', 512: 'iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAIAAAB7GkOtAAANbUlEQVR4nO3dPW4sxxmG0aHBRCsgd3B3QO5BgHMlZCY49goMr0CxoYzRzQ1oD1yCdsAdKFUw8MXIvBz2T1V1Vb3npKJY3Zip7+nuGVE3dw9PJwDy/O3oAwDgGAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAh1e/QB0IW315frP3D/+NzmSCjFa8qnbu4eno4+Bo706Zi4ZGQMwWvKQh4BRVs1KTb8PO15TVlOAHJt2/nmRc+8pqwiAKH27Hnzok9eU9YSgET7d7t50RuvKRsIAEAoAYhT6kLPBWM/vKZsIwAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACDU7dEHEOTv//rP0YdQ2HxnRCev6X///Y+jDyGCANTVyXaCsVxuHDGoRwBqMfqhiPNWkoEaBKA8ox+Kk4EaBKAkox+qkoGyfAuoGNMf2rDXShGAMrwjoSU7rggBKMB7Edqz7/YTgL28C+Eodt9OArCL9x8cyx7cQwC2886DHtiJmwnARt5z0A/7cRsBAAglAFu43IDe2JUbCABAKAFYzYUG9MneXEsAAEIJwDouMaBndugqAgAQSgAAQgkAQCgBWMHjReiffbqcAACEEgCAUAIAEEoAAEIJQJyff/ujq9/Dfl5TthEAgFACkGj/hZ5Lxd54TdlAAELt2e0mRZ+8pqwlALm27XmTomdeU1YRgGhrd75J0T+vKcvdHn0AHOy8/3/98YclP8YQvKYsJACcTmbBjLymfMojIIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQRghV9//OHoQwA+YZ8uJwAAoQQAIJQAAIQSgHU8XoSe2aGrCABAKAFYzSUG9MneXEsAAEIJwBYuNKA3duUGAgAQSgA2crkB/bAftxGA7bznoAd24mYCsIt3HhzLHtxDAPby/oOj2H07CUAB3oXQnn23nwCU4b0ILdlxRQhAMd6R0Ia9Vsrt0QcwlfP78uff/jj6QGBORn9ZAlCeDEBxRn8NAlCLDEARRn89AlDX5XtXDGAhQ78NAWjHexroim8BAYQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAg1O3RB0At94/PVX//2+tL1d9/ybks1/JcGJ07gDnVnjJtlmi2kHMhkwBMyDjrc6GZzoU5CMBsGm/+qss5l1GWY1ACMJVDtn2lRZ3LiIsyFgEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBGAqb68v0yzqXEZclLEIwGwab/uqyzmXUZZjUAIwoWabv8FCzqXnhRidAMzJOOttiWYLmf4sd3P38HT0MQzD1oIh3D8+H30IY3AHABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACDU7dEHQC33j89Vf//b60vV33/JuSzX8lwYnTuAOdWeMm2WaLaQcyGTAEzIOOtzoZnOhTkIwGwab/6qyzmXUZZjUAIwlUO2faVFncuIizIWAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEYCpvry/TLOpcRlyUsQjAbBpv+6rLOZdRlmNQAjChZpu/wULOpeeFGJ0AzMk4622JZguZ/ix3c/fwdPQxDMPWgiHcPz4ffQhjcAcAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACHV79AEA2b5+WfRjP/1e+TgSCQDQ0MJxv+RflITdBACob/PcX/I7lWArAQCqqTH3r6yiBCsJAFBBm9H/3UVlYDHfAgKK+vrlmOl/cQBv/3w98gDG4Q4AKOTYuf9X5wbc//J49IF0TQCA3Xoa/Zdk4DqPgIB9ep3+33gi9BEBAHbofvqfacB3eQQ0rfvH56q//+31pervv+Rclmt3LoOM/m88DnrPHcCcak+ZNks0W8i5rDba9P/GrcAlAZiQcdbnQvOcy7DT/0wDvhGA2TSbMg2Wcy49Ljf49D/TgDMBmErjKVN1UefS46JTTP8zDTgJALDURNP/TAMEAFhguul/Ft4AAQA+M+n0P0tugAAAV009/c9iGyAAwMcCpv9ZZgMEACCUAAAfiLn8Pwu8CRAA4HvCpv9ZWgMEAHhn2Om//2+9RTVAAIBJnKe/v/e5nAAAfzXm5f/l3N/ZgJybAAEAhvd+4t//8uhW4FMCAFwY8/L/I5sbEHITIADA2K5PefcBVwgA8D8DXv4vme/bGpBwEyAAwKiWT3YfCXyXAACn02m8y/8NA33tvzL9TYAAAOPxVKcIAZjK2+vLNIs6lxEX7Znp/54AzKbxtq+6nHNpt9xQz382XP5vnv5zZ0MAJtRs1jRYyLn0vNAhfJZbkADMyTjrbYlmC5n+7819Fb/Hzd3D09HHMIy5txa5Bnn+c+D0n/W2wx0AMADX/jUIANA7078SAQAmZPovIQBA12Z9/t4DAQD65eFPVQIA2Tr+ClA/03/WoggA0KN+pv/EBAAobP9Te9O/DQEASjrP7vaf3Jr+GwgAUMzl3N/cgJZ/6y2cAABlvB/cDf6fLewhAEABHw3uVQPdo//GBADY6/rgXjjWTf/2BADYZcng/vRnTP9DCACw3fLBfeUnTf+jCMAK94/PRx8CdGTt4C74Aa/pX4QAABttmMJFvilEKQIAbLezAR7+HEsAINtPv+/8BZsbMND0n/U2RQCAvYo8C6q0EFcIwDo+B4bvajCaTf/iBAAoo+qANv1rEIDV3ATARyqNadO/EgEASjKsByIAEG/3F4H+T9kGHF6UWb8CdBKAbTwFgutKTe3Dp//cBACoYv/sNv1rE4CN3AQwldJPgc72TPBOpv/Ez39OArCHBsCnts3xTqb/9AQAqMs075YA7OImgHnUeQp0tqoB/QRj7uc/JwHYTwNgiYVjvZ/pn0AACtAAJlHzJuB0dbif/1FX03/6y//T6XRz9/B09DFM4u315ehDgN2+fmmwyOVs7WroXxIA1tEAZtCkAZ1LmP4nj4DK8iwIGIgAFKYBDK/yJwH9C7n8PwlADRoADEEAqtAAxhZ8E5Bz+X/yIXBtPhZmYHmfBkdN/5M7gNrcCjCwsPuAtOl/EoAG7h+fZQDokEdArXkoxGAyHgQFXv6fBOAoMsBIZm9A5vQ/CUAn9IDezduA2Ol/EgBgoW7/aM8eydP/5ENgYKH5ZuV8Z7SWAABLzTQxZzqXzQQAWGGOuTnHWewnAMA6o0/P0Y+/IAEAVht3ho575DX4FhCw3UBfDTL633MHAGw3ylQd5TgbEwBgl/5na/9HeBSPgIAyOnwcZPRfJwBASZ1kwOhfQgCA8g7MgNG/nAAAtTTOgNG/lgAA1VUtgbm/mQAA7RQsgbm/nwAAR1qYBOO+BgEACOU/BAMIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhBIAgFACABBKAABCCQBAKAEACCUAAKEEACCUAACEEgCAUAIAEEoAAEIJAEAoAQAIJQAAoQQAIJQAAIQSAIBQAgAQSgAAQgkAQCgBAAglAAChBAAglAAAhPoT2HEy0diyGI8AAAAASUVORK5CYII='}
PWA_MANIFEST = '{"id": "/", "name": "Stunden-Manager", "short_name": "Stunden", "lang": "de", "start_url": "/", "scope": "/", "display": "standalone", "background_color": "#f1f5f9", "theme_color": "#17365d", "icons": [{"src": "/pwa/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"}, {"src": "/pwa/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"}]}'
PAGES={'/':'Eingabe','/kalender':'Kalender','/uebersicht':'Jahresübersicht','/nettolohn':'Nettolohn','/urlaub':'Urlaubsplanung','/zusatzstunden':'Überstunden','/au':'Arbeitsunfähigkeit','/einstellungen':'Einstellungen'}
CSS += '''
.proposal-calendar {
 display:grid;
 grid-template-columns:repeat(7,minmax(0,1fr));
 gap:3px;
 margin:10px 0 18px;
}
.proposal-calendar-head {
 text-align:center;
 font-size:11px;
 font-weight:bold;
 padding:4px 0;
}
.proposal-calendar-cell {
 min-width:0;
 min-height:56px;
 padding:4px 2px;
 border-radius:6px;
 border:1px solid #dce5ef;
 display:flex;
 flex-direction:column;
 justify-content:center;
 align-items:center;
 text-align:center;
}
.proposal-calendar-cell strong {font-size:15px}
.proposal-calendar-cell small {
 font-size:9px;
 line-height:1.1;
 overflow-wrap:anywhere;
}
.proposal-calendar-proposed {background:#4285D9;color:white}
.proposal-calendar-holiday {background:#EF5350;color:white}
.proposal-calendar-existing {background:#FFA726;color:#17212b}
.proposal-calendar-weekend {background:#B0BEC5;color:#17212b}
.proposal-calendar-work {background:white;color:#17212b}
.proposal-calendar-other {background:#e5eaf0;color:#17212b}
@media(max-width:600px) {
 .proposal-calendar-cell {min-height:54px;padding:3px 1px}
 .proposal-calendar-cell strong {font-size:14px}
 .proposal-calendar-cell small {font-size:8px}
 .calendar-cell small {font-size:8px;line-height:1.05;overflow-wrap:anywhere}
}
'''

def page(body, s=None, path='/', status=200, *, CSS, HTMLResponse, PAGES, VERSION_FOOTER):
    nav=''
    if s:
        nav='<nav>'+''.join(f'<a class="{"active" if p==path else ""}" href="{p}">{n}</a>' for p,n in PAGES.items())+f'<form class="logout" method="post" action="/logout"><input type="hidden" name="csrf" value="{s["csrf"]}"><button>Abmelden</button></form></nav>'
    return HTMLResponse(f'<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#17365d"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="default"><meta name="apple-mobile-web-app-title" content="Stunden"><link rel="manifest" href="/manifest.webmanifest"><link rel="apple-touch-icon" sizes="180x180" href="/pwa/icon-180.png"><link rel="icon" href="/pwa/icon-192.png"><title>Stunden-Manager</title><style>{CSS}</style></head><body><header><div><strong>Stunden-Manager</strong><br><small>Persönliche Arbeitszeitverwaltung</small></div></header>{nav}<main>{body}</main><footer>{VERSION_FOOTER}<script src="/month-ui.js" defer></script><script src="/save-ui.js" defer></script><script src="/pwa-init.js" defer></script><script src="/settings-ui.js" defer></script></body></html>',status_code=status)

def login_page(error='', status=200, *, html, page):
    return page(f'<section><h1>Anmelden</h1><p class="error">{html.escape(error)}</p><form method="post" action="/login"><label for="u">Benutzername</label><input id="u" name="username" autocomplete="username" required maxlength="80"><label for="p">Passwort</label><input id="p" type="password" name="password" autocomplete="current-password" required maxlength="256"><p><button>Anmelden</button></p></form></section>',status=status)

def opts(values, chosen, *, html):
    return ''.join(f'<option value="{html.escape(k)}"{" selected" if k==chosen else ""}>{html.escape(v)}</option>' for k,v in values.items())

def yearnav(year, path):
    return f'<div class="yearnav"><a href="{path}?year={year-1}">‹ {year-1}</a><strong>{year}</strong><a href="{path}?year={year+1}">{year+1} ›</a></div>'

from sm_worktime import credit_holiday, holiday_credit

def entry_page(s, year, month, notice='', *, overtime_day='', open_day='', overtime_editor, CODES, LFZ, MONTHS, STATUS_STYLE, WEEKDAYS, ZoneInfo, date, datetime, day_rows, default_day, deficit, display_status, fmt, html, monthrange, nrw_holidays, opts, page, rules, timedelta, unpaid_vacation_dates, vacation_config, vacation_days, week_dates, yearnav):
    today=datetime.now(ZoneInfo('Europe/Berlin')).date()
    prev=date(year,month,1)-timedelta(days=1)
    nxt=date(year,month,monthrange(year,month)[1])+timedelta(days=1)
    options=opts({str(i):m for i,m in enumerate(MONTHS,1)},str(month))
    body=f'<section><h1>Stundenerfassung</h1>{yearnav(year,"/")}<div class="yearnav"><a href="/?year={prev.year}&month={prev.month}">‹</a><form method="get" action="/" class="monthselect"><input type="hidden" name="year" value="{year}"><select name="month" aria-label="Monat">{options}</select></form><a href="/?year={nxt.year}&month={nxt.month}">›</a></div><p><a class="button" href="/?year={today.year}&month={today.month}&amp;tag={today.isoformat()}#row-{today.isoformat()}">Heute</a></p><details><summary>Hinweise zur Eingabe</summary><p class="muted">Sollstunden sind vorausgefüllt. Nur Abweichungen speichern. Feiertagsarbeit: Status Arbeit und tatsächliche Stunden eingeben. Feiertagsstunden samt Zuschlag werden automatisch als Zeit gutgeschrieben. Auf Wunsch fließen die tatsächlich gearbeiteten Stunden in den Lohn ein. Manuelle Überstunden nur zusätzlich erfassen. Zeitblöcke, Zuschläge und Auszahlung direkt eingeben und zusammen mit dem Tag speichern.</p></details>'
    if notice: body+=f'<p class="notice">{html.escape(notice)}</p>'
    bad=deficit(vacation_config(s['user_id'],year),vacation_days(s['user_id'],year))
    if month in dict(bad): body+=f'<p class="warning">Urlaubsdefizit: {dict(bad)[month]} unbezahlte Tage. <a class="button" href="/urlaub?year={year}">Planung prüfen</a></p>'
    body+=f'</section><section id="m{month}"><h2>{MONTHS[month-1]} {year}</h2>'
    unpaid_dates=unpaid_vacation_dates(s['user_id'],year)
    rule=rules(s['user_id'],year)
    for d,v,holiday,saved in day_rows(s['user_id'],year):
        if d.month!=month: continue
        key=display_status(d,v,holiday,unpaid_dates)
        classes='status-'+STATUS_STYLE[key][0]
        if d==today: classes+=' today'
        iso=d.isoformat(); tag=f'{WEEKDAYS[d.weekday()]} {d:%d.%m.}'; kw=d.isocalendar().week
        detail=html.escape(('Unbezahlter Urlaub · ' if key=='unpaid' else '')+(holiday or f'KW {kw:02d}'))
        if credit_holiday(d) and v['code']=='' and v['minutes']:
            detail+=' · Feiertagsarbeit'
            if 'holiday_pay' not in v: detail+=' · Alt-Eintrag: für Zeitgutschrift neu speichern'
            else: detail+=' · '+fmt(holiday_credit(d,v['minutes'],v['holiday_pay'],rule))+' h automatische Zeitgutschrift'
        holiday_field=f'<div class="holiday-allocation"><label><input type="checkbox" style="width:auto" name="holiday_pay" value="1" {"checked" if v.get("holiday_pay") else ""}> Gearbeitete Feiertagsstunden in die Lohnberechnung einbeziehen</label></div>' if credit_holiday(d) else ''
        if holiday and v['code']=='F' and v['extra']:
            detail+=' · Alt-Eintrag mit Überstunden: Abrechnung prüfen'
        if d.day==1 or d.weekday()==0:
            _, segment=week_dates(iso)
            body+=f'<div class="weekhead"><div><strong>KW {kw:02d}</strong><small>{d:%d.%m.} – {segment[-1]:%d.%m.}</small></div><a class="button" href="/woche?beginn={iso}">Woche bearbeiten</a></div>'
        special=[]
        if v['extra']: special.append(f'{fmt(v["extra"])} h Überstunden')
        if v['lfz']: special.append('Lohnfortzahlung: '+LFZ[v['lfz']])
        if v.get('holiday_pay'): special.append('Feiertagsstunden im Lohn')
        elif credit_holiday(d) and v['code']=='' and v['minutes']: special.append('Feiertagsarbeit')
        summary=html.escape('Weitere Angaben'+(' · '+' · '.join(special) if special else ''))
        status=html.escape(STATUS_STYLE[key][1])
        badge='Gespeichert' if saved else 'Vorgabe'
        hours=f'{fmt(v["minutes"])} h' if v['minutes'] or key in ('','doctor','sw') else '–'
        extra_summary=f'<span class="day-special">{html.escape(" · ".join(special))}</span>' if special else ''
        expanded=' open' if iso in (open_day,overtime_day) else ''
        body+=f'<details class="day-row {classes}" id="row-{iso}"{expanded}><summary class="day-summary"><strong>{tag}</strong><span>{status}</span><span class="day-hours">{hours}</span><span class="day-badge">{badge}</span>{extra_summary}</summary>'
        body+=f'<form class="day {classes}" id="d{iso}" method="post" action="/tag" data-entry-form="day" data-entry-day="{iso}"><input type="hidden" name="csrf" value="{s["csrf"]}"><input type="hidden" name="day" value="{iso}"><p class="dayname muted">{detail}</p><div><label for="k{iso}">Status</label><select id="k{iso}" name="code">{opts(CODES,v["code"])}</select></div><div><label for="h{iso}">Gearbeitet (h)</label><input id="h{iso}" name="hours" data-default="{fmt(default_day(d,nrw_holidays(d.year),rule)["minutes"])}" inputmode="decimal" maxlength="12" value="{fmt(v["minutes"])}" required></div><button class="entry-save" aria-label="{tag} speichern">Speichern</button><details class="day-options"{" open" if iso==overtime_day else ""}><summary>{summary}</summary><div class="day-options-fields"><div><label for="z{iso}">Überstunden (manuell, ohne Zuschläge)</label><input id="z{iso}" name="extra" inputmode="decimal" maxlength="12" value="{fmt(v["extra"])}" required></div><div class="lfz"><label for="l{iso}">LFZ</label><select id="l{iso}" name="lfz">{opts(LFZ,v["lfz"])}</select></div>{holiday_field}<input type="hidden" name="entry_blocks" value="pending">{overtime_editor(d,v)}</div></details></form></details>'
        if d.day==monthrange(year,d.month)[1]: body+='</section>'
    return page(body+'<script src="/overtime-ui.js?v=1.1.36.6" defer></script>',s,'/')

def entry_week_day(d,v,holiday,saved,editor,*,CODES,LFZ,WEEKDAYS,fmt,opts,html,default_minutes,is_holiday):
    iso=str(d); tag=f'{WEEKDAYS[d.weekday()]} {d:%d.%m.}'
    body=f'<div class="week-entry-day" data-entry-day="{iso}"><h3><label><input type="checkbox" name="days" value="{iso}" style="width:auto"> {tag} {html.escape(holiday)} {"(gespeichert)" if saved else ""}</label></h3>'
    body+=f'<div class="week-entry-fields"><div><label>Status<select data-entry-field="code">{opts(CODES,v["code"])}</select></label></div><div><label>Gearbeitet (h)<input data-entry-field="hours" inputmode="decimal" maxlength="12" data-default="{fmt(default_minutes)}" value="{fmt(v["minutes"])}"></label></div><div><label>Überstunden (manuell, ohne Zuschläge)<input data-entry-field="extra" inputmode="decimal" maxlength="12" value="{fmt(v["extra"])}"></label></div><div><label>LFZ<select data-entry-field="lfz">{opts(LFZ,v["lfz"])}</select></label></div></div>'
    if is_holiday: body+=f'<label><input type="checkbox" style="width:auto" data-entry-field="holiday_pay" {"checked" if v.get("holiday_pay") else ""}> Gearbeitete Feiertagsstunden in die Lohnberechnung einbeziehen</label>'
    return body+editor+'</div>'

def week_hidden(fields, *, html):
    return ''.join(f'<input type="hidden" name="{k}" value="{html.escape(str(v),quote=True)}">' for k,v in fields)

def vacation_pay_form(s, year, month, *, MONTHS, has_prior_statement, hidden, money, opening_statement, soka_config, soka_ledger, vacation_pay_config):
    opening,pct,actual=vacation_pay_config(s['user_id'],year)
    prior=opening_statement(s['user_id'],year)
    transfer=prior[1] if prior is not None else (soka_ledger(s['user_id'],year-1)[-1]['transfer'] if has_prior_statement(s['user_id'],year) else soka_config(s['user_id'],year)[4])
    return f'<section><details><summary>Urlaubsvergütung (SOKA-BAU)</summary><p>Prognose. Automatischer finanzieller Übertrag (falls vorhanden): {money(round(transfer)) if transfer is not None else "—"}. Bei früherem Kontoauszug hat der daraus berechnete Übertrag Vorrang. Mindesturlaubsvergütung ist enthalten. Für genaue Abrechnung Monatsbetrag aus Lohnabrechnung eintragen.</p><form method="post" action="/urlaubsverguetung">{hidden(s,year)}<input type="hidden" name="month" value="{month}"><p>Regulärer Satz: {pct} %. Berechnungswerte unter Einstellungen.</p><label>Tatsächliche Urlaubsvergütung {MONTHS[month-1]} (€), optional</label><input name="actual" inputmode="decimal" value="{actual[month]/100 if month in actual else ""}"><p>Leer = Prognose. Der tatsächliche Monatsbetrag ersetzt die Prognose, nicht zusätzlich.</p><button>Urlaubsvergütung speichern</button></form></details></section>'

def calendar_page(s, year, month, *, MONTHS, STATUS_STYLE, WEEKDAYS, ZoneInfo, date, datetime, day_rows, display_status, export_links, html, monthrange, opts, page, school_complete, school_holidays, timedelta, unpaid_vacation_dates, yearnav):
    uid=s['user_id']; today=datetime.now(ZoneInfo('Europe/Berlin')).date()
    first=date(year,month,1); last=date(year,month,monthrange(year,month)[1])
    prev=first-timedelta(days=1); nxt=last+timedelta(days=1)
    options=opts({str(i):m for i,m in enumerate(MONTHS,1)},str(month))
    body=f'<section><h1>Kalender</h1>{yearnav(year,"/kalender")}<div class="yearnav"><a href="/kalender?year={prev.year}&month={prev.month}" aria-label="Vorheriger Monat">‹</a><form method="get" action="/kalender" class="monthselect"><input type="hidden" name="year" value="{year}"><select name="month" aria-label="Monat">{options}</select></form><a href="/kalender?year={nxt.year}&month={nxt.month}" aria-label="Nächster Monat">›</a></div><p><a class="button" href="/kalender?year={today.year}&month={today.month}">Aktueller Monat</a></p><h2>{MONTHS[month-1]} {year}</h2><p class="muted">Nur Übersicht · zukünftige Tage zeigen die aktuelle Planung.</p>'
    body+=export_links(year,month,back='/kalender')
    rows={d:(v,h) for d,v,h,_ in day_rows(uid,year) if d.month==month}
    unpaid=unpaid_vacation_dates(uid,year)
    school=[(name,date.fromisoformat(a),date.fromisoformat(b)) for name,a,b in school_holidays()]
    counts={k:0 for k in STATUS_STYLE}; short={'':'Arbeit','U':'Urlaub','K':'Krank','F':'Feiertag','X':'Frei','A':'Arzt','SW':'SKA','KK':'Kind krank','unpaid':'Unbez.'}
    body+='<div class="calendar"><div class="calendar-head">KW</div>'+''.join(f'<div class="calendar-head">{w}</div>' for w in WEEKDAYS)
    start=first-timedelta(days=first.weekday()); end=last+timedelta(days=6-last.weekday()); d=start
    while d<=end:
        if d.weekday()==0: body+=f'<div class="calendar-kw">{d.isocalendar().week:02d}</div>'
        if d not in rows: body+='<div class="calendar-empty" aria-hidden="true"></div>'
        else:
            v,h=rows[d]; key=display_status(d,v,h,unpaid); counts[key]+=1
            style,label,_=STATUS_STYLE[key]; ferien=[name for name,a,b in school if a<=d<=b]
            desc=html.escape(' · '.join([d.strftime('%d.%m.%Y'),label]+([h] if h else [])+ferien),quote=True)
            classes='calendar-cell status-'+style+(' today' if d==today else '')+(' school' if ferien else '')
            day_label=html.escape('FT-Arbeit' if h and v['code']=='' and v['minutes'] else h if h else short[key],quote=True)
            body+=f'<div class="{classes}" title="{desc}" aria-label="{desc}"><strong>{d.day}</strong><small>{day_label}</small></div>'
        d+=timedelta(days=1)
    body+='</div><div class="calendar-legend">'+''.join(f'<span class="legend status-{style}">{label}</span>' for style,label,_ in STATUS_STYLE.values())+'</div><p class="muted">Violette Unterkante: NRW-Schulferien. Umrandung: heute.</p>'
    if not school_complete(year): body+='<p class="warning">Ferientermine für dieses Jahr nicht vollständig hinterlegt.</p>'
    body+='</section><section><h2>Monatszusammenfassung</h2><div class="grid">'+''.join(f'<div class="tile status-{STATUS_STYLE[k][0]}">{STATUS_STYLE[k][1]}<strong>{n} {"Tag" if n==1 else "Tage"}</strong></div>' for k,n in counts.items())+'</div></section>'
    return page(body,s,'/kalender')

def export_links(year, month=None, back='/uebersicht', *, quote):
    q=f'year={year}'+(f'&amp;month={month}' if month else '')
    back_arg=quote(back,safe='')
    return f'<p><a class="button" href="/export/pdf?{q}&amp;back={back_arg}">PDF {"Monat" if month else "Jahr"}</a> <a class="button" href="/export/xlsx?{q}">Excel {"Monat" if month else "Jahr"}</a></p>'

def overview(s, year, path, *, MONTHS, PAGES, annual_rows, budget_table, config, export_links, fmt, hour_amount, money, month_totals, overtime_rate, page, rules, vacation_carry, vacation_config, vacation_days, whole, winter_config, yearnav):
    cfg=config(s['user_id'],year); rule=rules(s['user_id'],year); rows=list(annual_rows(s['user_id'],year))
    body=f'<section><h1>{PAGES[path]}</h1>{yearnav(year,path)}<p class="muted">Jahresvorschau einschließlich zukünftiger Sollstunden.</p>'
    if path=='/zusatzstunden':
        weeks={}
        for d,v in rows:
            k=d.isocalendar()[:2]; weeks[k]=weeks.get(k,0)+v['extra']
        rate=overtime_rate(s['user_id'],year)
        rate_display=money(rate) if rate is not None else 'Nicht festgelegt'
        body+=f'<p>Überstunden-Stundensatz: <strong>{rate_display}</strong></p><p class="muted">Beträge separat vom regulären Entgelt.</p>'
        amount=lambda n: money(hour_amount(n,rate)) if rate is not None else '—'
        total_amount=money(sum(hour_amount(n,rate) for n in weeks.values())) if rate is not None else '—'
        body+='<div class="scroll"><table><tr><th>Kalenderwoche</th><th>Überstunden (h)</th><th>Betrag</th></tr>'+''.join(f'<tr><td>KW {w:02d}{f" ({y})" if y!=year else ""}</td><td>{fmt(n)}</td><td>{amount(n)}</td></tr>' for (y,w),n in weeks.items())+f'<tr><th>Gesamt</th><th>{fmt(sum(weeks.values()))}</th><th>{total_amount}</th></tr></table></div></section>' 
        return page(body,s,path)
    body+=export_links(year,back='/uebersicht')
    if any(v.get('vac_estimate_missing') for d,v in rows):body+='<p class="warning">Urlaubsvergütung: Geldübertrag fehlt; vorläufiger Stundenlohn-Ersatzwert. Bitte im Nettolohn ergänzen.</p>'
    keys=['work','doctor','vac','vac_unpaid','sick','fest','sw','unpaid','child','ot_weighted','long','paid']; totals={k:0 for k in keys}; gross_total=pension_total=bonus_total=winter_total=vac_money_total=0
    wc=winter_config(s['user_id'],year)
    table='<div class="scroll"><table><tr><th>Monat</th><th class="status-work">Arbeit h</th><th class="status-doctor">Arzt h</th><th class="status-vac">Urlaub h</th><th class="status-unpaid">Urlaub unbez. (Tage)</th><th class="status-sick">LFZ h</th><th class="status-fest">Feiertag h</th><th class="status-sw" title="Saisonkurzarbeit">SKA h</th><th class="status-sick">AU unbez. h</th><th class="status-child">Kind krank (Tage)</th><th>Überstd. inkl. Zuschläge (h)</th><th>Tage über 8 h</th><th>Bezahlt h</th><th>Stundenlohn</th><th>Urlaubsvergütung</th><th>Sonderzahlung</th><th>Pensionskasse</th><th>Entgelt*</th><th>Wintergeld</th></tr>'
    column_styles={'work':'work','doctor':'doctor','vac':'vac','vac_unpaid':'unpaid','sick':'sick','fest':'fest','sw':'sw','unpaid':'sick','child':'child'}
    for m in range(1,13):
        t,rate,bonus,pension,gross,winter=month_totals(rows,m,cfg,wc,rule)
        for k in keys: totals[k]+=t[k]
        winter_total+=winter; vac_money_total+=t['vac_money']
        gross_total+=gross; pension_total+=pension; bonus_total+=bonus
        table+=f'<tr><td>{MONTHS[m-1]}</td>'+''.join(f'<td class="status-{column_styles.get(k,chr(32))}">{t[k] if k in ("long","vac_unpaid","child") else fmt(t[k])}</td>' for k in keys)+f'<td>{money(rate)}</td><td>{money(t["vac_money"])}</td><td>{money(bonus)}</td><td>{money(pension)}</td><td>{money(gross)}</td><td>{money(winter)}</td></tr>'
    table+='<tr><th>Gesamt</th>'+''.join(f'<th>{totals[k] if k in ("long","vac_unpaid","child") else fmt(totals[k])}</th>' for k in keys)+f'<th>—</th><th>{money(vac_money_total)}</th><th>{money(bonus_total)}</th><th>{money(pension_total)}</th><th>{money(gross_total)}</th><th>{money(winter_total)}</th></tr></table></div>'
    vc=vacation_config(s['user_id'],year); used=sum(1 for d,v in rows if v['vac']>0); remaining=vacation_carry(vc,vacation_days(s['user_id'],year)); unpaid_days=totals['vac_unpaid']
    body+=f'<div class="grid"><div class="tile">Urlaub bezahlt<strong>{used} Tage</strong></div><div class="tile">Unbezahlte Urlaubstage<strong>{unpaid_days} Tage</strong></div><div class="tile">Resturlaub (Jahresvorschau)<strong>{whole(remaining)} Tage</strong></div></div>'
    body+=budget_table(vc,vacation_days(s['user_id'],year))
    body+=f'<div class="grid"><div class="tile">Entgelt*<strong>{money(gross_total)}</strong></div><div class="tile">Arbeitsstunden<strong>{fmt(totals["work"])}</strong></div><div class="tile">Arztbesuch bezahlt<strong>{fmt(totals["doctor"])}</strong></div></div>'+table+'<p class="muted">* Stundenentgelt plus Sonderzahlungen abzüglich Pensionskasse, kein Netto. Wintergeld wird separat ausgewiesen (bis zum eingestellten Endmonat und ab dem eingestellten Dezembertag; nur tatsächliche Arbeitsstunden). Überstunden sind als Zeitwert inklusive Zuschlägen dargestellt, automatische Feiertagsgutschriften nur einmal. Für die Nettolohnberechnung ausgewählte Überstunden sind im Entgelt enthalten. Ausfall durch Saisonkurzarbeit nicht. AU: {rule["lfz_days"]} Kalendertage, manuell übersteuerbar.</p></section>'
    return page(body,s,path)

def hidden(s, year):
    return f'<input type="hidden" name="csrf" value="{s["csrf"]}"><input type="hidden" name="year" value="{year}">'

def budget_table(cfg, days, detail=False, *, Fraction, MONTHS, decdays, vacation_ledger, whole):
    out='<div class="scroll"><table><tr><th>Monat</th><th>Anfangsbestand</th><th>Zugang*</th><th>Bezahlt (Tage)</th><th>Unbezahlt (Tage)</th><th>SOKA-Rest</th><th>Bestand Folgemonat</th></tr>' if detail else '<div class="scroll"><table><tr><th>Monat</th><th>Verfügbare volle Tage</th></tr>'
    for v in vacation_ledger(cfg,days):
        m=v['month']; n=Fraction(v['company'],12); missing=len(v['unpaid'])
        out+=f'<tr><td>{MONTHS[m-1]}</td>'
        if detail:
            out+=f'<td>{decdays(v["opening"]/12)}{" (Kontoauszug/Übertrag)" if v["from_statement"] else ""}</td><td>{decdays(v["gain"]/12)}</td><td>{len(v["paid"])}</td><td class="{"error status-unpaid" if missing else ""}">{missing}</td><td>{decdays(v["rest"]/12)}</td><td>{decdays(v["next_balance"]/12)}{" (Kontoauszug)" if v["anchors"] else ""}</td>'
        else: out+=f'<td class="{"error status-unpaid" if missing else "status-vac"}">{-missing if missing else whole(n)}</td>'
        out+='</tr>'
    result=out+'</table></div>'+('<p>* Zugang bereits im Anfangsbestand enthalten. Bei Kontoauszug wird kein zusätzlicher Zugang zum Folgemonat addiert.</p>' if detail else '')
    if cfg['carry']>0 and not detail:
        result+='<p class="warning"><strong>Alturlaub: Bestand unter Vorbehalt.</strong> Rechnerischer Übertrag ohne automatischen Verfall. Reguläre Ansprüche und MUV aus Kurzarbeit haben andere Fristen als MUV aus Krankheit. Bitte offenen Bestand und Fristen anhand des SOKA-BAU-Kontoauszugs prüfen. Nur weiterhin beim Arbeitgeber nutzbare Tage und Vergütung als Stichtag erfassen.</p>'
    return result

def proposal_calendar(uid, start, weeks, proposed_days, *, day_rows, html, timedelta):
    work_end=start+timedelta(days=7*(weeks-1)+4)

    rows={}
    for year in range(start.year-1,work_end.year+2):
        rows.update({d:(v,h) for d,v,h,_ in day_rows(uid,year)})

    proposed=set(proposed_days)

    def is_day_off(d):
        if d.weekday()>=5:
            return True
        row=rows.get(d)
        if row:
            v,h=row
            return bool(h) or v['code'] in ('F','X','U')
        return False

    # Gesamten zusammenhängenden Freizeitblock ermitteln.
    free_start=start
    cursor=start-timedelta(days=1)
    while is_day_off(cursor):
        free_start=cursor
        cursor-=timedelta(days=1)

    free_end=work_end
    cursor=work_end+timedelta(days=1)
    while is_day_off(cursor):
        free_end=cursor
        cursor+=timedelta(days=1)

    # Kalender auf vollständige Wochen erweitern.
    grid_start=free_start-timedelta(days=free_start.weekday())
    grid_end=free_end+timedelta(days=6-free_end.weekday())

    names=('Mo','Di','Mi','Do','Fr','Sa','So')
    out=['<div class="proposal-calendar">']
    out.extend(f'<div class="proposal-calendar-head">{n}</div>' for n in names)

    d=grid_start
    while d<=grid_end:
        v,h=rows[d]
        code=v['code']

        if h or code=='F':
            cls,label='holiday',h or 'Feiertag'
        elif d in proposed:
            cls,label='proposed','Urlaub'
        elif code=='U':
            cls,label='existing','Urlaub'
        elif d.weekday()>=5 or code=='X':
            cls,label='weekend','Frei'
        elif code in ('K','SW','A','KK'):
            cls,label='other',{'K':'Krank','SW':'Saisonkurzarbeit',
                               'A':'Arzt','KK':'Kind krank'}[code]
        else:
            cls,label='work','Arbeit'

        title=html.escape(f'{d:%d.%m.%Y} · {label}',quote=True)
        out.append(
            f'<div class="proposal-calendar-cell proposal-calendar-{cls}" '
            f'title="{title}"><strong>{d.day}</strong>'
            f'<small lang="de" style="display:block;width:100%;'
            f'white-space:normal;word-break:normal;overflow-wrap:anywhere;'
            f'hyphens:auto;text-align:center;'
            f'font-size:clamp(6px,1.65vw,9px);line-height:1.15">'
            f'{html.escape("SKA" if code=="SW" and label=="Saisonkurzarbeit" else label)}</small></div>'
        )
        d+=timedelta(days=1)

    out.append('</div>')
    return ''.join(out)

def planning_page(s, year, *, budget_table, date, decdays, hidden, new_deficits, page, proposal_calendar, school_complete, school_holidays, soka_detail, suggestions, vacation_config, vacation_days, vacation_ledger, vacation_section, yearnav):
    uid=s['user_id']; cfg=vacation_config(uid,year); days=vacation_days(uid,year)
    body=f'<section class="planning"><h1>Urlaubsplanung</h1>{yearnav(year,"/urlaub")}<p><a class="button" href="/einstellungen?year={year}&amp;bereich=urlaub#urlaubseinstellungen">Urlaubseinstellungen</a></p><p>Urlaub wird nach Beschäftigungstagen berechnet und erst im Folgemonat verfügbar. Januar nur Übertrag. Restanspruch des laufenden Jahres zum Jahresende kaufmännisch gerundet, sofern kein Kontoauszug vorliegt.</p>{budget_table(cfg,days)}'
    body+='<p class="muted">Negative Werte zeigen unbezahlte Urlaubstage ausschließlich im jeweiligen Monat. Das SOKA-Konto bleibt davon unberührt.</p>'
    body+='</section><section><h2>Schulferien NRW</h2>'
    for name,a,b in school_holidays():
        if a[:4]<=str(year)<=b[:4]: body+=f'<p><strong>{name}</strong>: {date.fromisoformat(a):%d.%m.%Y} – {date.fromisoformat(b):%d.%m.%Y}</p>'
    if not school_complete(year):
        body+=f'<p class="warning">Ferientermine nicht vollständig hinterlegt. <a class="button" href="/einstellungen?year={year}&amp;bereich=ferien#ferieneinstellungen">Ferientermine verwalten</a></p>'
    body+='<p><a href="https://bass.schule.nrw/Inhalt/191.htm">Amtliche Ferienordnung NRW</a></p></section>'
    # existing one-time planning form, without duplicate settings fields
    old=vacation_section(s,year); body+='<section class="planning"><h2 id="urlaubstage">Jährliche Urlaubsplanung</h2>'+old.split('<h2>Jährliche Urlaubsplanung</h2>',1)[1]
    body+='<section id="urlaubszeitraeume"><h2>Günstige Urlaubszeiträume</h2><p class="muted">Vorschläge umfassen ausschließlich vollständige Arbeitswochen (Montag bis Freitag). Jede Woche muss einen NRW-Feiertag enthalten. Die Brückentag-Einstellung wird berücksichtigt. Bereits eingetragener Urlaub und unmittelbar angrenzende Urlaubsblöcke werden ausgeschlossen.</p>'
    for ds,(a,b,weeks,free_days) in suggestions(uid,year):
        bad=new_deficits(cfg,days,days|set(ds))
        week_label='Arbeitswoche' if weeks==1 else 'Arbeitswochen'
        leave_label='zusätzlicher Urlaubstag' if len(ds)==1 else 'zusätzliche Urlaubstage'
        body+=f'<p><strong>{a:%d.%m.} – {b:%d.%m.}</strong>: {len(ds)} {leave_label} für {free_days} zusammenhängende freie Tage ({weeks} vollständige {week_label}). <span class="error">{"Urlaubsdefizit" if bad else ""}</span></p>'
        body+=proposal_calendar(uid,a,weeks,ds)
        body+=f'<form method="post" action="/urlaub-vorschlag">{hidden(s,year)}'+''.join(f'<input type="hidden" name="days" value="{d}">' for d in ds)+'<button>Übernehmen / prüfen</button></form>'
    body+='</section><section><details><summary>Detaillierte Urlaubsberechnung</summary>'+f'<p>Übertrag: {decdays(cfg["carry"])} Tage. Regulärer Dezemberzugang (bei Stichtag bereits enthalten): {decdays(vacation_ledger(cfg,days)[-1]["pending"]/12)} Tage.</p>'+budget_table(cfg,days,True)+'</details></section>'
    return page(body+soka_detail(uid,year),s,'/urlaub')

def confirm_vacation(s, year, days, action, *, MONTHS, hidden, new_deficits, page, vacation_config, vacation_days):
    existing=vacation_days(s['user_id'],year)
    bad=new_deficits(vacation_config(s['user_id'],year),existing,existing|set(days))
    if not bad: return None
    body='<section><h1>Urlaubsdefizit</h1><p class="warning">Nicht genügend Urlaub verfügbar. Trotzdem übernehmen?</p>'+''.join(f'<p>{MONTHS[m-1]}: {n} Tage fehlen</p>' for m,n in bad)
    body+=f'<form method="post" action="{action}">{hidden(s,year)}<input type="hidden" name="confirmed" value="yes">'+''.join(f'<input type="hidden" name="days" value="{d}">' for d in days)+'<button>Trotzdem übernehmen</button></form><p><a class="button" href="/urlaub?year='+str(year)+'">Abbrechen</a></p></section>'
    return page(body,s,'/urlaub')

def vacation_section(s, year, *, carry_input, db, html, rules, school_complete, vacation_config, vacation_proposals):
    cfg=vacation_config(s['user_id'],year); proposals=vacation_proposals(year,rules(s["user_id"],year))
    with db() as c: saved={r[0] for r in c.execute('SELECT day FROM work_days WHERE user_id=? AND day>=? AND day<?',(s['user_id'],f'{year}-01-01',f'{year+1}-01-01'))}
    body=f'<section><h2>Urlaub {year}</h2><form method="post" action="/urlaubswerte"><input type="hidden" name="csrf" value="{s["csrf"]}"><input type="hidden" name="year" value="{year}"><label>Jahresanspruch (Tage)</label><input type="number" min="0" max="366" name="allowance" value="{cfg["allowance"]}" required><label>Übertrag (Tage)</label><input name="carry" inputmode="decimal" value="{carry_input(cfg["carry"])}" {"readonly" if cfg.get("prior_statement") else ""} required><small>{"Aus Kontoauszügen und Vorjahren berechnet. Korrektur über neuen Kontoauszug." if cfg.get("prior_statement") else "Übertrag inklusive Bruchteilen; unveränderte Eingabe erhält den exakten Wert."}</small><p><button>Urlaubswerte speichern</button></p></form><h2>Jährliche Urlaubsplanung</h2>'
    if cfg['applied']: return body+'<p>Planung bereits übernommen. Änderungen direkt in der Stundenerfassung.</p></section>'
    body+= '<p>Einmalig übernehmen. Bereits gespeicherte Tage werden nicht überschrieben.</p>'
    if not school_complete(year): body+='<p class="error">Weihnachtsferien nicht vollständig hinterlegt. Fehlende Tage manuell erfassen.</p>'
    body+=f'<form method="post" action="/urlaubsplanung"><input type="hidden" name="csrf" value="{s["csrf"]}"><input type="hidden" name="year" value="{year}">'
    for d,n in proposals.items():
        iso=d.isoformat(); exists=iso in saved
        body+=f'<label><input style="width:auto;min-height:0" type="checkbox" name="days" value="{iso}" {"disabled" if exists else "checked"}> {d:%d.%m.%Y} – {html.escape(n)} {"(bereits erfasst)" if exists else ""}</label>'
    return body+'<p><button>Ausgewählten Urlaub einmalig übernehmen</button></p></form></section>'

def rule_section(s, year, *, HOUR_FIELDS, RULE_FIELDS, fmt, hidden, rules, OT_PRESET_FIELDS, overtime_rate, Decimal):
    rule=rules(s['user_id'],year)
    body=f'<section><h2>Arbeitszeiten und Berechnungsregeln</h2><form method="post" action="/berechnungswerte">{hidden(s,year)}<input type="hidden" name="scope" value="worktime"><p class="muted">Änderungen gelten für das gewählte Jahr, auch rückwirkend für Berechnungen. Die Eingabe übernimmt die geänderte Arbeitszeit automatisch nur für Tage, die noch nicht gespeichert sind. Tage über 8 h: feste Grenze 7,5 h.</p>'
    for k,label,lo,hi in RULE_FIELDS:
        if k.startswith('calendar_'):continue
        value=fmt(rule[k]) if k in HOUR_FIELDS else rule[k]
        body+=f'<label>{label}</label><input name="{k}" inputmode="decimal" value="{value}" required>'
    body+='<button>Berechnungsregeln speichern</button></form></section>'
    rate=overtime_rate(s['user_id'],year)
    body+=f'<section><details id="ueberstundeneinstellungen"><summary>Überstunden und Zuschläge</summary><form method="post" action="/ueberstunden-satz">{hidden(s,year)}<input type="hidden" name="destination" value="settings"><label>Überstunden-Stundensatz (€)</label><input name="rate" inputmode="decimal" value="{Decimal(rate)/100 if rate is not None else ""}" required><p class="muted">Der Stundensatz gilt für das ganze gewählte Jahr, auch für vorhandene Überstunden.</p><p><button>Stundensatz speichern</button></p></form><form method="post" action="/berechnungswerte">{hidden(s,year)}<input type="hidden" name="scope" value="overtime"><h3>Vorgaben für manuelle Zeitblöcke</h3>'
    for k,label in OT_PRESET_FIELDS:
        body+=f'<label>{label} (%)</label><input name="{k}" inputmode="decimal" value="{Decimal(rule[k])/100}" required>'
    body+=f'<p><label><input style="width:auto" type="checkbox" name="ot_default_paid" value="1" {"checked" if rule["ot_default_paid"] else ""}> Neue manuelle Zeitblöcke: Überstunden werden als Lohn ausgezahlt</label></p><p class="muted">Die Zuschlagsvorgaben können je Zeitblock übernommen und geändert werden. Samstag ist eine alternative Vorgabe für den Überstundenzuschlag, kein zusätzlicher Zuschlag. Bereits gespeicherte Zeitblöcke bleiben unverändert.</p><h3>Automatische Sonn- und Feiertagsberechnung</h3>'
    for k,label,lo,hi in RULE_FIELDS:
        if not k.startswith('calendar_'):continue
        body+=f'<label>{label}</label><input name="{k}" inputmode="decimal" value="{rule[k]}" required>'
    body+=f'<p class="muted">Aktuelle Feiertagsvorgabe: {rule["calendar_holiday_pct"]} % Zuschlag ({100+rule["calendar_holiday_pct"]} % Gesamtvergütung). Alle Zuschläge werden auf 100 % Grundlohn aufgerechnet: 200 % Zuschlag ergeben 300 % Gesamtvergütung. In manuellen Zeitblöcken wird der volle Zuschlag als Vorgabe angeboten. Änderungen der automatischen Regeln gelten rückwirkend für das gewählte Jahr. Die bestehende Sonderregel für Feiertage am Sonntag bleibt erhalten.</p>'
    body+=f'<p><label><input style="width:auto" type="checkbox" name="calendar_sfn_confirm" value="1" {"checked" if rule.get("calendar_sfn_confirm") else ""}> Steuerbegünstigung für reguläre Sonntagsarbeit bestätigen</label></p><p class="muted">Nur aktivieren, wenn die Zuschläge zusätzlich zum Grundlohn gezahlt werden und alle erfassten Stunden tatsächlich auf den jeweiligen Kalendertag entfallen; der eingestellte Stundenlohn muss dem steuerlichen Grundlohn entsprechen. Sonst bleiben die Zuschläge vollständig steuer- und SV-pflichtig. Gilt rückwirkend für das gewählte Jahr. Feiertags-Zeitgutschriften werden nicht automatisch steuerbegünstigt. Bereits manuell erfasste Bruttokorrekturen prüfen.</p>'
    return body+'<button>Zuschläge und Vorgaben speichern</button></form></details></section>'

def telegram_section(s, year, *, db, hidden, html):
    with db() as c: cfg=c.execute('SELECT * FROM telegram_config WHERE id=1').fetchone()
    with db() as c: schedule=c.execute('SELECT reminder_time FROM telegram_schedule WHERE id=1').fetchone()
    reminder=schedule[0] if schedule else '19:00'
    enabled=bool(cfg and cfg['enabled']); chat=html.escape(cfg['chat'],quote=True) if cfg else ''
    return f'<section><details><summary>Telegram-Benachrichtigungen</summary><p>Status: {"Aktiv" if enabled else "Deaktiviert"}. Warnung bei neuen Fehlern, Sammelerinnerung täglich zur eingestellten Uhrzeit (Standard 19:00 Uhr), Entwarnung nach Behebung. Prüfung alle 15 Minuten.</p><form method="post" action="/telegram-config">{hidden(s,year)}<label><input type="checkbox" style="width:auto" name="enabled" value="1" {"checked" if enabled else ""}> Benachrichtigungen aktivieren</label><label>Bot-Token</label><input type="password" name="token" autocomplete="off" placeholder="{"Gespeichert – leer lassen zum Beibehalten" if cfg and cfg["token"] else "Token von BotFather"}" maxlength="128"><label>Chat-ID</label><input name="chat" value="{chat}" maxlength="21" autocomplete="off"><label>Erinnerungszeit (Europe/Berlin)</label><input type="time" name="reminder" value="{reminder}" required><p><button>Telegram-Einstellungen speichern</button></p></form><form method="post" action="/telegram-test">{hidden(s,year)}<button>Testnachricht senden</button></form><p class="muted">Test verwendet gespeicherte Einstellungen. Keine Stunden-, Lohn- oder Krankheitsdaten werden gesendet.</p></details></section>'

def payroll_archive_section(s, year, *, db, hidden, html):
    with db() as c:
        rows=c.execute('SELECT year,sha256,received FROM payroll_pap_archive ORDER BY year DESC,received DESC').fetchall()
        sent=c.execute('SELECT MAX(year) FROM payroll_reminder_sent').fetchone()[0]
    lines=''.join(f'<li>{r["year"]} – {html.escape(r["received"][:10])} – Prüfsumme {r["sha256"][:12]}</li>' for r in rows)
    return f'<section><h2>Lohnsteuer-Berechnungsgrundlagen</h2><p>Die Lohnsteuerberechnung verwendet die integrierte PAP-2026-Implementierung. Die Original-XML-Datei des BMF kann separat heruntergeladen und hier archiviert werden; sie wird nicht mitgeliefert. Archivierte Dateien werden niemals automatisch ausgeführt.</p><ul>{lines}</ul><p>Telegram-Erinnerung jährlich am 5. Januar um 19:00 Uhr (bei Ausfall Wiederholung im Januar). Letztes Versandjahr: {sent or "noch keines"}.</p><p><a href="https://www.bmf-steuerrechner.de/interface/pseudocodes.xhtml">BMF: XML-Pseudocodes</a></p><form method="post" action="/pap-upload" enctype="multipart/form-data">{hidden(s,year)}<label>XML-Datei (max. 1 MB)</label><input type="file" name="pap" accept=".xml,.xhtml,application/xml,text/xml" required><p><button>Datei archivieren</button></p></form></section>'

def snapshot_section(s, year, *, Decimal, Fraction, ZoneInfo, carry_input, date, datetime, db, decdays, hidden, html, money, monthrange, opening_statement, soka_snapshots):
    uid=s['user_id']; snapshots=soka_snapshots(uid,year)
    prior=opening_statement(uid,year)
    if prior is not None: snapshots[date(year-1,12,31)]=prior
    latest=max(snapshots) if snapshots else None
    today=datetime.now(ZoneInfo('Europe/Berlin')).date()
    default=latest or (date(year,12,31) if year<today.year else date(year,today.month-1,monthrange(year,today.month-1)[1]) if year==today.year and today.month>1 else date(year,1,31))
    d,c=snapshots[latest] if latest else (None,None)
    dayval=carry_input(d) if d is not None else ''
    cashval=f'{Decimal(c)/100:.2f}' if c is not None else ''
    out=f'<section><h2>SOKA-BAU – Kontoauszug / Stichtag</h2><p>Beide Bestände am Monatsletzten gelten als bereits verfügbarer Anfangsbestand des Folgemonats. Der 31.12. des Vorjahres ist der Anfangsbestand für Januar. Für den Stichtagsmonat wird nichts erneut gutgeschrieben. Spätere Monate werden neu berechnet, auch in bereits angelegten Folgejahren. Ein neuer Kontoauszug hat Vorrang vor früher gespeicherten Jahresüberträgen. Eine exakte Zuordnung der Altansprüche nach Entstehungsjahr ist aus einem Gesamtbestand allein nicht möglich. Monatskorrekturen sollten möglichst zum Monatsende abgeglichen werden.</p><form method="post" action="/soka-stichtag">{hidden(s,year)}<label>Stichtag</label><input type="date" name="day" value="{default.isoformat()}" min="{year-1}-12-31" max="{year}-12-31" required><label>Verbleibende Urlaubstage</label><input name="days" inputmode="decimal" value="{dayval}" required><label>Verbleibende Urlaubsvergütung inklusive Urlaubsgeld (€)</label><input name="amount" inputmode="decimal" value="{cashval}" required><button>Kontostand speichern</button></form><p>Die Eingaben werden gespeichert; eine Korrektur am selben Stichtag ersetzt dessen Berechnungswert, die frühere Fassung bleibt im Archiv. Ältere Stichtage gelten für die damaligen Zeiträume.</p>'
    if latest:out+=f'<p>Letzter Stichtag: {latest:%d.%m.%Y} · {decdays(d)} Tage · {money(c)}</p>'
    with db() as conn: records=conn.execute('SELECT day,days,cents,created FROM soka_snapshots WHERE user_id=? AND day>=? AND day<=? ORDER BY day DESC,id DESC',(uid,f'{year-1}-12-31',f'{year}-12-31')).fetchall()
    out+='<details><summary>Archiv der Kontostände</summary>'
    seen=set()
    for day,days,cents,created in records:
        label='ersetzt' if day in seen else 'aktiv ab Folgemonat';seen.add(day)
        out+=f'<p>{date.fromisoformat(day):%d.%m.%Y} · {decdays(Fraction(days))} Tage · {money(cents)} · {label} · erfasst {html.escape(created[:16].replace("T"," "))}</p>'
    return out+'</details></section>'

def soka_settings(s, year, *, Decimal, MONTHS, ZoneInfo, date, datetime, db, has_prior_statement, hidden, money, opts, soka_config, vacation_pay_config):
    uid=s['user_id']; minimum,j,a,months,_=soka_config(uid,year)
    opening,pct,_=vacation_pay_config(uid,year)
    val=lambda n: '' if n is None else f'{Decimal(n)/100:.2f}'
    out=f'<section><h2>SOKA-BAU – Berechnungswerte</h2><form method="post" action="/soka-werte">{hidden(s,year)}<label>Reguläre Urlaubsvergütung (%)</label><input name="rate" inputmode="decimal" value="{pct}" required><label>Mindesturlaubsvergütung (%)</label><input name="minimum" inputmode="decimal" value="{minimum}" required><label>Gemeldeter Tarifstundenlohn vor Lohnerhöhung (€), optional</label><input name="jan" inputmode="decimal" value="{val(j)}"><label>Gemeldeter Tarifstundenlohn nach Lohnerhöhung (€), optional</label><input name="apr" inputmode="decimal" value="{val(a)}"><p>Leer = jeweiliger eingestellter Stundenlohn. Monatswerte unten überschreiben die Schätzung.</p><label>Finanzieller Übertrag laut Kontoauszug (€), optional</label><input name="opening" inputmode="decimal" value="{val(opening)}" {"readonly" if has_prior_statement(uid,year) else ""}><small>{"Übertrag wird aus früheren Kontoauszügen berechnet; Korrektur über neuen Kontoauszug." if has_prior_statement(uid,year) else ""}</small><button>Speichern</button></form><hr><form method="post" action="/soka-monat">{hidden(s,year)}<label>Monat</label><select name="month">{opts({str(i):m for i,m in enumerate(MONTHS,1)},str(datetime.now(ZoneInfo("Europe/Berlin")).month))}</select><label>Tatsächlich gemeldeter SOKA-Bruttolohn (€), optional</label><input name="gross" inputmode="decimal"><label>Gemeldeter Tarifstundenlohn (€), optional</label><input name="tariff" inputmode="decimal"><p>Leer = jeweilige automatische Schätzung; Speichern ersetzt die Monatskorrektur.</p><button>Monatskorrektur speichern</button></form>'
    for m,(gross,tariff) in sorted(months.items()):out+=f'<p>{MONTHS[m-1]}: Brutto {val(gross) or "automatisch"}, Tariflohn {val(tariff) or "automatisch"}</p>'
    out+='</section>'
    with db() as c: records=c.execute('SELECT origin,kind,cents FROM soka_deadlines WHERE user_id=? ORDER BY origin,kind',(uid,)).fetchall()
    out+=f'<section><h2>SOKA-BAU – Fristenkontrolle</h2><p>Offene Altansprüche aus dem Kontoauszug getrennt erfassen. Restbeträge nach Urlaubnahme oder Entschädigung selbst aktualisieren; 0 entfernt den Eintrag. Erinnerungen 90, 30 und 7 Tage vor der regulären Frist. Kein automatischer Verfall; Sonderfälle und Hinweispflichten prüfen.</p><form method="post" action="/soka-frist">{hidden(s,year)}<label>Entstehungsjahr</label><input name="origin" type="number" min="2000" max="2100" value="{year-1}" required><label>Anspruchsart</label><select name="kind"><option value="regular">Regulär</option><option value="seasonal">Kurzarbeit / Saison-KUG</option><option value="sickness">MUV Krankheit</option></select><label>Offener Betrag (€)</label><input name="amount" inputmode="decimal" required><button>Frist speichern</button></form>'
    from sm_vacation import soka_deadline_status
    today=datetime.now(ZoneInfo('Europe/Berlin')).date()
    out+='<p class="muted">Status zum heutigen Tag nach Regelfristen. Erfasste Beträge sind offene Prüfposten, keine zugesagten Entschädigungen. Hinweispflichten und Sonderfälle beachten.</p>'
    for origin,kind,cents in records:
        expiry,compensation,status=soka_deadline_status(origin,kind,today)
        out+=f'<p>{origin} · {dict(regular="Regulär",seasonal="Kurzarbeit",sickness="Krankheit")[kind]} · {money(cents)} · Urlaub bis {expiry:%d.%m.%Y}, Entschädigung bis {compensation:%d.%m.%Y} · <strong>{status}</strong></p>'
    return out+'</section>'

def settings_page(s, message='', status=200, year=None, *, section='', password_min_length, rules, DB, Decimal, KMK_URL, ZoneInfo, carry_input, config, datetime, fmt, hidden, html, json, kug_section, overtime_rate, page, payroll_archive_section, rule_section, school_status, snapshot_section, soka_settings, telegram_section, time, vacation_config, winter_config, yearnav):
    year=year or datetime.now(ZoneInfo('Europe/Berlin')).year
    cfg=config(s['user_id'],year)
    body=f'<section><h1>Einstellungen</h1>{yearnav(year,"/einstellungen")}<form method="post" action="/jahreswerte"><input type="hidden" name="csrf" value="{s["csrf"]}"><input type="hidden" name="year" value="{year}"><label>Erster Stundenlohn (€)<input name="jan" inputmode="decimal" value="{cfg["jan_cents"]/100:.2f}" required></label><label>Zweiter Stundenlohn (€)<input name="apr" inputmode="decimal" value="{cfg["apr_cents"]/100:.2f}" required></label><label>Pensionskasse monatlich (€)<input name="pension" inputmode="decimal" value="{cfg["pension_cents"]/100:.2f}" required></label><label>Max. bezahlter Arztbesuch (h/Tag)<input name="doctor" inputmode="decimal" value="{fmt(cfg["doctor_minutes"])}" required></label><p><button>Jahreswerte speichern</button></p></form></section><section><h2>App-Passwort ändern</h2><p>{html.escape(message)}</p><form method="post" action="/passwort"><input type="hidden" name="csrf" value="{s["csrf"]}"><label>Aktuelles Passwort<input type="password" name="current" autocomplete="current-password" required maxlength="256"></label><label>Neues Passwort<input type="password" name="new" autocomplete="new-password" required minlength="{password_min_length}" maxlength="256"></label><label>Neues Passwort wiederholen<input type="password" name="confirm" autocomplete="new-password" required minlength="{password_min_length}" maxlength="256"></label><p><button>Passwort ändern</button></p></form><p class="muted">Mindestens {password_min_length} Zeichen. Eine lange Passphrase ist möglich. Andere Anmeldungen werden beendet.</p></section>'
    marker='<section><h2>App-Passwort ändern</h2>'
    pos=body.index(marker)
    password=body[pos:]
    body=body[:pos]
    # Keep the existing forms and endpoints inside the relevant category.
    import re
    soka=snapshot_section(s,year)+soka_settings(s,year)
    soka=re.sub(r'<section><h2>SOKA-BAU – (.*?)</h2>(.*?)</section>',r'<details><summary>\1</summary>\2</details>',soka,flags=re.S)
    work=rule_section(s,year)
    if section=="ueberstunden": work=work.replace('<details id="ueberstundeneinstellungen">', '<details id="ueberstundeneinstellungen" open>',1)
    body+=work
    advanced='<section><details><summary>SOKA-BAU</summary>'+soka+'</details></section>'
    wc=winter_config(s['user_id'],year)
    advanced+=f'<section><h2>Wintergeld</h2><form method="post" action="/wintergeld-werte"><input type="hidden" name="csrf" value="{s["csrf"]}"><input type="hidden" name="year" value="{year}"><label>Wintergeld pro Stunde (€)<input name="rate" inputmode="decimal" value="{Decimal(wc["rate_cents"])/100:.2f}" required></label><label>Beginn im Dezember (Tag)<input type="number" name="start_day" min="1" max="31" value="{wc["start_day"]}" required></label><p><button>Wintergeld speichern</button></p></form></section>'
    vc=vacation_config(s['user_id'],year)
    body+=f'<section><details id="urlaubseinstellungen" {"open" if section=="urlaub" else ""}><summary>Urlaub</summary><form method="post" action="/urlaubswerte">{hidden(s,year)}<label>Jahresurlaub (Tage)<input type="number" min="0" max="366" name="allowance" value="{vc["allowance"]}" required></label><label>Übertrag (Tage)<input name="carry" inputmode="decimal" value="{carry_input(vc["carry"])}" {"readonly" if vc.get("prior_statement") else ""} required></label><small>{"Aus Kontoauszügen und Vorjahren berechnet. Korrektur über neuen Kontoauszug." if vc.get("prior_statement") else "Übertrag inklusive Bruchteilen; unveränderte Eingabe erhält den exakten Wert."}</small><p><button>Urlaubswerte speichern</button></p></form>'
    rule=rules(s['user_id'],year)
    body+=f'<h3>Vorgeschlagene Urlaubstage</h3><form method="post" action="/berechnungswerte">{hidden(s,year)}<input type="hidden" name="scope" value="vacation">'
    for key,label in (('rose','Rosenmontag vorschlagen'),('bridge','Brückentage vorschlagen'),('christmas','Weihnachtsferien vorschlagen')):
        body+=f'<p><label><input style="width:auto" type="checkbox" name="{key}" value="1" {"checked" if rule[key] else ""}> {label}</label></p>'
    body+=f'<p><button>Vorschläge speichern</button></p></form><p><a class="button" href="/urlaub?year={year}#urlaubstage">Vorgeschlagene Urlaubstage ansehen</a></p></details></section>'
    advanced+=f'<section><h2>Neues Kalenderjahr</h2><form method="post" action="/neues-jahr">{hidden(s,year)}<p>Ab 2027 werden noch nicht gespeicherte Jahreswerte automatisch aus dem Vorjahr abgeleitet (letzter Stundenlohn ohne angenommene Erhöhung). Resturlaub wird aus dem Vorjahr berechnet. Optional können die Werte fest gespeichert werden. Bestehende Daten bleiben erhalten. Urlaub anschließend im Menü Urlaubsplanung auswählen.</p><button>Jahr {year+1} vorbereiten</button></form></section>'
    maintenance='<section><h2>Datensicherung</h2><p>Automatische SQLite-Sicherung täglich um 03:15 Uhr, Aufbewahrung 14 Tage. Die letzten fünf geprüften Update-Sicherungen bleiben separat erhalten. Systemjournal: Zielgrenze 50 MB im Container. Speicherwarnung ab 80 %, kritisch ab 90 % (oder bei geringem freien Speicher).</p><p>Verwaltung und Wiederherstellung ausschließlich per SSH: <code>sudo stunden-manager-backup list</code></p></section>'
    maintenance+='<section><h2>Systemstatus</h2><p>Lokale Prüfung alle 15 Minuten. Keine automatische Reparatur.</p>'
    try:
        monitor=json.loads((DB.parent/'monitor.json').read_text())
        age=time.time()-float(monitor['timestamp'])
        maintenance+=f'<p>Letzte Prüfung: {datetime.fromtimestamp(monitor["timestamp"],ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M")}</p>'
        if age>1800: maintenance+='<p class="warning">Systemprüfung ist nicht aktuell.</p>'
        for item in monitor['checks']:
            level=item['level']; color={'ok':'#17643a','warning':'#855400','error':'#a51d2d'}.get(level,'#536579')
            label={'ok':'OK','warning':'Warnung','error':'Fehler'}.get(level,'Unbekannt')
            maintenance+=f'<p><strong style="color:{color}">{label}: {html.escape(item["name"])}</strong><br>{html.escape(item["detail"])}</p>'
    except (OSError,ValueError,KeyError,TypeError): maintenance+='<p class="warning">Noch kein gültiger Systemstatus vorhanden.</p>'
    maintenance+='<p class="muted">Details per SSH: <code>sudo stunden-manager-monitor --show</code></p></section>'
    sync=school_status()
    maintenance+=f'<section><h2>Ferientermine NRW</h2><p>Quelle: <a href="{KMK_URL}">Kultusministerkonferenz</a></p><p>Letzter Erfolg: {html.escape(sync.get("success") or "noch keiner")}</p><p>Letzter Versuch: {html.escape(sync.get("attempt") or "noch keiner")}</p>'
    if sync.get('error'): maintenance+=f'<p class="warning">Abruf fehlgeschlagen: {html.escape(sync["error"])}. Gespeicherte Termine bleiben erhalten.</p>'
    maintenance+=f'<form method="post" action="/ferien-aktualisieren">{hidden(s,year)}<button>Ferientermine jetzt aktualisieren</button></form></section>'+payroll_archive_section(s,year)+telegram_section(s,year)+password
    advanced+=kug_section(s,year)
    def panels(content):
        return re.sub(r'<section><h2>(.*?)</h2>(.*?)</section>',
                      r'<section><details><summary>\1</summary>\2</details></section>',content,flags=re.S)
    maintenance_panels=panels(maintenance)
    if section=='ferien':
        maintenance_panels=maintenance_panels.replace('<details><summary>Ferientermine NRW</summary>', '<details id="ferieneinstellungen" open><summary>Ferientermine NRW</summary>',1)
    groups=(
        '<section><details><summary>Erweitert</summary>'+panels(advanced)+'</details></section>'
        +'<section><details'+(' open' if message or section=='ferien' else '')+'><summary>Wartung und Konto</summary>'+maintenance_panels+'</details></section>'
    )
    notice=f'<p class="notice">{html.escape(message)}</p>' if message else ''
    return page(notice+panels(body)+groups,s,'/einstellungen',status)

def kug_section(s, year, *, KUG_URL, db, hidden, html):
    with db() as c: row=c.execute('SELECT received FROM kug_tables WHERE year=?',(year,)).fetchone()
    state='Tabelle vorhanden: '+html.escape(row[0][:10]) if row else 'Keine geprüfte Tabelle für dieses Jahr.'
    return f'<section><h2>Kurzarbeitergeld – Berechnungsgrundlagen</h2><p>{state}</p><p><a href="{KUG_URL}">Amtliche Tabelle (Bundesagentur für Arbeit)</a>. Bitte Standardtabelle für sozialversicherungspflichtige Beschäftigte verwenden.</p><form method="post" action="/kug-refresh">{hidden(s,year)}<button>Amtliche Tabelle abrufen</button></form><form method="post" action="/kug-upload" enctype="multipart/form-data">{hidden(s,year)}<label>PDF-Tabelle für {year}<input type="file" name="pdf" accept="application/pdf,.pdf" required></label><button>Tabelle prüfen und speichern</button></form></section>'

CSS += """#abrechnungspositionen fieldset{min-width:0;border:1px solid #dce5ef;border-radius:8px;margin:12px 0;padding:12px}#abrechnungspositionen select{max-width:100%}#abrechnungspositionen input[type=checkbox]{width:auto;min-height:0;margin-right:6px}"""

def net_positions_form(s, year, month, positions, revision, *, MONTHS, hidden, html,
                       new_position=None, removed=(), error='', error_row=None, conflicted=False):
    def select(label, field, selected, options):
        return f'<label>{label}<select name="{field}">' + ''.join(
            f'<option value="{value}"{" selected" if value == selected else ""}>{text}</option>'
            for value, text in options
        ) + '</select></label>'

    classes = [('regular', 'Laufendes Entgelt'), ('once', 'Einmalzahlung'), ('none', 'Nicht ansetzen')]
    out = f'''<section id="abrechnungspositionen"><h2>Sonderzahlungen und Korrekturen – {MONTHS[month-1]}</h2>
    <p>Hier kannst du je Monat weitere Beträge mit Plus- oder Minuszeichen erfassen. Wähle die Zuordnung für Lohnsteuer, Sozialversicherung und SOKA-BAU anhand der Abrechnung. Die Auswahl „Bisherige Behandlung“ erhält die Berechnung einer übernommenen Bruttokorrektur.</p>
    <p>Eine Rückrechnung für einen anderen Abrechnungsmonat bitte dort erfassen. Ein hinterlegter SOKA-Istbruttolohn hat Vorrang.</p>
    <form method="post" action="/nettolohn-positionen">{hidden(s,year)}
    <input type="hidden" name="month" value="{month}"><input type="hidden" name="revision" value="{revision}">'''
    blank = dict(name='', cents=0, tax='regular', sv='regular', soka='no')
    if error:
        out+=f'<p class="error" role="alert">{html.escape(error)}</p>'
    for index, position in enumerate([*positions, new_position if new_position is not None else blank]):
        existing = index < len(positions)
        title = f'Position {index+1}' if existing else 'Neue Position'
        soka_options = [('no', 'Nein'), ('yes', 'Ja')]
        if position['soka'] == 'legacy':
            soka_options.append(('legacy', 'Bisherige Behandlung'))
        amount = position.get('cents',0)
        default = f'{"-" if amount < 0 else ""}{abs(amount)//100},{abs(amount)%100:02d}' if existing else ''
        euros = html.escape(position.get('amount',default),quote=True)
        name = html.escape(position['name'], quote=True)
        out += f'''<fieldset{' disabled' if conflicted else ''}{' aria-describedby="positions-error"' if index==error_row else ''}><legend>{title}</legend>
        <label>Bezeichnung <input name="name" maxlength="80" value="{name}"></label>
        <label>Betrag (+/− €) <input name="amount" inputmode="decimal" maxlength="12" value="{euros}"></label>'''
        if index==error_row:
            out+=f'<p id="positions-error" class="error">{html.escape(error)}</p>'
        out += select('Lohnsteuer', 'tax', position['tax'], classes)
        out += select('Sozialversicherung', 'sv', position['sv'], classes)
        out += select('SOKA-BAU', 'soka', position['soka'], soka_options)
        if existing:
            out += f'<label><input type="checkbox" name="remove" value="{index}"{" checked" if index in removed else ""}> Position entfernen</label>'
        out += '</fieldset>'
    if error:
        out+=f'<p><a class="button" href="/nettolohn?year={year}&amp;month={month}#abrechnungspositionen">Zum gespeicherten Stand</a></p>'
    if not conflicted:
        out+='<p><button>Positionen speichern</button></p>'
    return out+'</form></section>'

def net_correction_form(s, year, month, *, MONTHS, hidden, html, net_correction):
    cor=net_correction(s['user_id'],year,month)
    out=f'<section><details><summary>Monatliche Abrechnungskorrekturen – {MONTHS[month-1]}</summary><p>Diese Felder gelten für die Nettolohnprognose. Stundenkorrekturen bitte nicht zusätzlich als Position erfassen.</p><form method="post" action="/nettolohn-korrektur">{hidden(s,year)}<input type="hidden" name="month" value="{month}">'
    for key,label in [('hours','Stundenkorrektur (+/− Stunden, aktueller Monatslohn)'),('vac','Urlaubsvergütung gesamt (€), Ersatzwert nur für Nettolohn'),('kug','Saison-Kurzarbeitergeld laut Abrechnung (€), leer = automatisch'),('kug_soll','KuG-Sollentgelt laut Abrechnung (€), optional'),('kug_ist','KuG-Istentgelt laut Abrechnung (€), optional'),('winter_hours','Wintergeld: zusätzliche oder fehlende Stunden (+/− h)'),('winter','Wintergeld laut Abrechnung (€), ersetzt auch Stundenkorrektur'),('ska_actual','SKA-Abzug laut Abrechnung (€), positiver Betrag'),('payout_adjust','Nachträgliche Auszahlungsdifferenzen gesamt (+/− €)'),('advance','Abschlag dieses Monats (€), leer = automatisch, wenn Nettolohn mindestens so hoch wie der Abschlag ist'),('annual','Voraussichtlicher Jahresarbeitslohn für PAP (€), optional'),('note','Notiz')]:
        out+=f'<label>{label}<input name="{key}" {"maxlength=500" if key=="note" else "inputmode=decimal"} value="{html.escape(cor[key],quote=True)}"></label>'
    return out+'<p>Leere optionale Felder verwenden die Prognose bzw. den Standardwert. Wintergeld-Stunden ändern nur das Wintergeld; ein eingetragener Wintergeldbetrag hat Vorrang. SKA-Abzug als positiven Betrag eingeben. Auszahlungsdifferenzen nur netto erfassen, nicht zusätzlich als Bruttokorrektur. Saison-KuG wird bei Saisonkurzarbeit Dezember–März automatisch geschätzt. Leere KuG-Felder verwenden die Prognose; 0 überschreibt ausdrücklich mit null. Soll-/Istentgelt bei Abweichungen zur Arbeitgeberabrechnung korrigieren. Für eine Korrektur des SOKA-Kontos bitte stattdessen den bestehenden Bereich Urlaubsvergütung nutzen.</p><button>Korrekturen speichern</button></form></details></section>'

def net_diagnostics(details, *, html):
    def pairs(items):
        return '<div class="scroll"><table>'+''.join('<tr><td>'+html.escape(str(k))+'</td><td>'+html.escape(str(v))+'</td></tr>' for k,v in items)+'</table></div>'
    out='<details><summary>Berechnungskontrolle – Einmalzahlungen und Jahresarbeitslohn</summary><p class="muted">Abrechnungsmonate bis einschließlich Auswahl: erfasste Werte. Folgemonate: reguläre Sollstunden mit bekanntem Stundenlohn und Pensionskasse, ohne rückwirkende Kenntnis späterer Ausfälle. Künftige Einmalzahlungen sind nicht in JRE4 enthalten. Arbeitgeberprognose kann abweichen.</p>'+pairs(details['tax'])
    out+='<div class="scroll"><table><thead><tr><th>Monat</th><th>Laufendes Steuerbrutto</th><th>Einmalzahlungen</th><th>Einmalzahlung in JRE4</th></tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in details['months'])+'</tbody></table></div></details>'
    return out+'<details><summary>Berechnungskontrolle – Saison-Kurzarbeitergeld</summary><p class="muted">Die Tabellenwerte werden nur bei automatischer Berechnung angezeigt. Bei manueller Auszahlung ist kein Tabellenbetrag verwendet worden.</p>'+pairs([({'Schlechtwetterstunden':'Saisonkurzarbeitsstunden','Entgeltausfall Schlechtwetter':'Entgeltausfall Saisonkurzarbeit'}.get(k,k),v) for k,v in details['kug']])+'</details>'

NET_COMPARISON_FIELDS = (
    ('tax_gross','Steuerbrutto',('Steuerbrutto',)),
    ('wage_tax','Lohnsteuer gesamt',('Lohnsteuer gesamt',)),
    ('insurance','KV, PV, RV und AV zusammen',('Krankenversicherung / private KV+PV','Pflegeversicherung','Rentenversicherung','Arbeitslosenversicherung')),
    ('pension_total','Pensionskasse gesamt',('Pensionskasse gesamt',)),
    ('employer_vl','Arbeitgeber-VL',('Arbeitgeber-VL zur Pensionskasse',)),
    ('net_wage','Nettolohn vor weiteren Abzügen und Zusätzen',('Voraussichtlicher Nettolohn',)),
)

def net_comparison_form(s, year, month, correction, result, comparison, *, Decimal, MONTHS, cents_round, hidden, html, net_display):
    forecast=dict(result)
    if forecast:
        forecast.setdefault('Pensionskasse gesamt',forecast.get('Pensionskasse'))
        forecast.setdefault('Arbeitgeber-VL zur Pensionskasse',0)
    predicted=forecast.get('Voraussichtliche Auszahlung')
    payout=correction['payout_actual']
    registered=None if payout=='' else cents_round(Decimal(payout)*100)
    draft,invalid,error=comparison or ({},'', '')
    stored=correction.get('statement_actual',{})

    def show(value, *, optional=False, signed=False):
        if value is None:
            return '–' if optional else net_display(value)
        return ('+' if signed and value>0 else '')+net_display(value)

    def difference(actual, estimate):
        return show(actual-estimate,signed=True) if actual is not None and estimate is not None else '–'

    def field(key,label,value):
        default='' if value is None else f'{Decimal(value)/100:.2f}'.replace('.',',')
        text=html.escape(draft.get(key,default),quote=True)
        issue=' aria-invalid="true" aria-describedby="vergleich-fehler"' if key==invalid else ''
        return f'<label for="vergleich-{key}">{label} (€)</label><input id="vergleich-{key}" name="{key}" inputmode="decimal" maxlength="10" value="{text}"{issue}>'

    out=f'<section id="abrechnungsvergleich"><h2>Abrechnungsvergleich – {MONTHS[month-1]} {year}</h2><div class="grid">'
    for key,label,value in (
        ('prognose','Voraussichtliche Auszahlung',show(predicted)),
        ('ist','Tatsächliche Auszahlung',show(registered,optional=True)),
        ('abweichung','Abweichung (Ist minus Prognose)',difference(registered,predicted)),
    ):
        out+=f'<div class="tile">{label}<strong id="vergleich-{key}">{value}</strong></div>'
    out+=f'</div><form method="post" action="/nettolohn-vergleich">{hidden(s,year)}<input type="hidden" name="month" value="{month}">'
    if error:
        out+=f'<p class="error" role="alert" id="vergleich-fehler">{html.escape(error)}</p>'
    out+=field('payout_actual','Tatsächliche Auszahlung',registered)
    out+='<p class="muted">Den ausgezahlten Betrag nach Abschlag eintragen. Leere Felder löschen den jeweiligen Istwert.</p>'
    out+=f'<details{" open" if invalid and invalid!="payout_actual" else ""}><summary>Einzelbeträge vergleichen</summary>'
    out+='<p class="muted">Optional kannst du Werte aus der Arbeitgeberabrechnung ergänzen. Sie ändern die Prognose nicht.</p><div class="grid">'
    for key,label,names in NET_COMPARISON_FIELDS:
        parts=[forecast.get(name) for name in names]
        estimate=sum(parts) if all(value is not None for value in parts) else None
        actual=stored.get(key)
        out+='<div class="tile">'+field(key,label,actual)
        out+=f'<p>Prognose: {show(estimate)}<br>Abweichung: <span id="vergleich-delta-{key}">{difference(actual,estimate)}</span></p></div>'
    return out+'</div></details><p><button>Istwerte speichern</button></p></form></section>'

def net_page(s, year, month, message='', *, comparison=None, status=200, Decimal, MONTHS, NET_BOOL, NET_FIELDS, PlainTextResponse, annual_rows, cents_round, hidden, html, net_calculate, net_config, net_correction, net_correction_form, net_positions_form, net_diagnostics, net_display, page, vacation_pay_form, yearnav):
    if not 1<=month<=12:return PlainTextResponse('Ungültiger Monat',400)
    n=net_config(s['user_id'],year,month); body=f'<section><h1>Nettolohn</h1>{yearnav(year,"/nettolohn")}<label for="net-month">Monat</label><form method="get" action="/nettolohn" class="monthselect"><input type="hidden" name="year" value="{year}"><select id="net-month" name="month" aria-label="Monat">'+''.join(f'<option value="{i}" {"selected" if i==month else ""}>{m}</option>' for i,m in enumerate(MONTHS,1))+'</select></form><p class="muted">Vorschau, keine verbindliche Abrechnung. NRW / außerhalb Sachsens. Reguläre Beschäftigung, volle SV-Monate; kein Midijob, Saison-KuG nach amtlicher Tabelle (Prognose), keine Krankengeldberechnung. Überstunden nur bei entsprechender Auswahl im Reiter Überstunden. Private Beiträge nur als Basisbeiträge erfasst. Sonderzahlungen anhand der Jahresvorschau.</p>'
    if message:body+=f'<p class="notice">{html.escape(message)}</p>'
    if year==2027: body+='<p class="warning"><strong>Vorläufige Nettolohnprognose 2027.</strong> Lohnsteuer nach PAP 2026 (BMF-Übergangsregelung vom 04.12.2026); Sozialversicherung mit Grenzen 2027. Spätere Korrektur nach Bekanntgabe des PAP 2027 erforderlich. Bitte den tatsächlichen KV-Zusatzbeitrag ab Januar in den persönlichen Berechnungsparametern prüfen. Für Saison-KuG ist die Tabelle des Jahres 2027 oder eine manuelle Abrechnung erforderlich.</p>'
    elif year>2027: body+='<p class="warning">Nettolohn für dieses Jahr noch nicht freigegeben: geprüfte Jahresgrundlagen fehlen. Arbeitszeit, Urlaub und Bruttoberechnungen bleiben verfügbar.</p>'
    cor=net_correction(s['user_id'],year,month)
    rows=[]; details={}; result=[]
    try:
        rows=list(annual_rows(s['user_id'],year))
        result=net_calculate(s['user_id'],year,month,n,rows,details)
    except ValueError as exc:
        body+=f'<p class="warning">{html.escape(str(exc))}</p>'
    body+='</section>'+net_comparison_form(s,year,month,cor,result,comparison,Decimal=Decimal,MONTHS=MONTHS,cents_round=cents_round,hidden=hidden,html=html,net_display=net_display)+'<section>'
    if result:
        body+='<details><summary>Vollständige Lohnberechnung</summary><div class="scroll"><table>'+''.join(f'<tr><td>{label}</td><td>{net_display(value)}</td></tr>' for label,value in result)+'</table></div></details>'
        if cor['advance']=='' and dict(result)['Voraussichtlicher Nettolohn']<cents_round(Decimal(n['advance'])*100) and Decimal(n['advance'])>0:
            body+='<p class="muted">Kein Abschlag: Der berechnete Arbeitgeber-Nettolohn liegt unter dem eingestellten Abschlag. Tatsächlich gezahlte Abschläge können unter Abrechnungskorrekturen eingetragen werden. Krankengeld wird nicht mitgerechnet.</p>' 
        body+='<details><summary>Detaillierte Berechnungskontrollen</summary>'+net_diagnostics(details)+'</details>'
        forecast=[]
        for m in range(1,13):
            try:
                estimate=net_calculate(s["user_id"],year,m,net_config(s["user_id"],year,m),rows)[-1][1]
                forecast.append(f'<tr><td>{MONTHS[m-1]}</td><td>{net_display(estimate)}</td></tr>')
            except ValueError as exc:
                forecast.append(f'<tr><td>{MONTHS[m-1]}</td><td>{html.escape(str(exc))}</td></tr>')
        body+='<details><summary>Netto-Jahresvorschau</summary><table>'+''.join(forecast)+'</table></details>'
    if any(v.get('vac_estimate_missing') for d,v in rows):body+='<p class="warning">Urlaubsvergütung: Geldübertrag fehlt; vorläufiger Stundenlohn-Ersatzwert.</p>'
    if any(v.get('vac',0)>0 for d,v in rows if d.month==month):
        body+='<p class="warning">Urlaubslohn: Altansprüche werden ohne automatischen Verfall fortgeschrieben. Bitte bei Urlaubnahme nach einer Regelfrist den tatsächlich nutzbaren Bestand prüfen und ggf. den Stichtag oder die tatsächliche Abrechnung erfassen.</p>'
    body+='</section>'+net_positions_form(s,year,month)+'<section><details><summary>Erweiterte Einstellungen und Korrekturen</summary><p class="muted">Nur bei Änderungen oder Abweichungen zur Lohnabrechnung erforderlich.</p>'+net_correction_form(s,year,month)+vacation_pay_form(s,year,month)+'<section><details><summary>Persönliche Berechnungsparameter</summary><p>Diese Werte gelten ab dem ausgewählten Monat bis zur nächsten gespeicherten Änderung. Frühere Monate bleiben unverändert. SKA-Vorgabe 0,8 % nach deinen Abrechnungen; bitte tatsächlichen Satz prüfen. Pensionskasse: bitte steuerliche und sozialversicherungsrechtliche Behandlung anhand deiner Abrechnung einstellen. Arbeitgeber-VL bei Bedarf aktivieren. Der Betrag wird an die Pensionskasse abgeführt und zählt zum Steuer- und SV-Brutto.</p><form method="post" action="/nettolohn-werte">'+hidden(s,year)+f'<input type="hidden" name="month" value="{month}">'
    for k,label,default,lo,hi in NET_FIELDS:
        body+=f'<label for="profile-{k}">{label}</label>'
        if k in NET_BOOL: body+=f'<select id="profile-{k}" name="{k}">'+''.join(f'<option value="{v}" {"selected" if Decimal(n[k])==v else ""}>{l}</option>' for v,l in [(1,'Ja'),(0,'Nein')])+'</select>'
        else:body+=f'<input id="profile-{k}" name="{k}" inputmode="decimal" value="{html.escape(str(n[k]),quote=True)}" required>'
    return page(body+'<p><button>Werte speichern und berechnen</button></p></form></details></section></details></section>',s,'/nettolohn',status)

def au_page(s, opened=0, sync_skipped=0, *, ZoneInfo, au_display_label, au_groups, au_match_groups, au_metrics, date, datetime, db, html, money, page, timedelta):
    today=datetime.now(ZoneInfo('Europe/Berlin')).date(); uid=s['user_id']; groups=au_groups(uid)
    esc=lambda x:html.escape(str(x),quote=True)
    fmtdate=lambda d:d.strftime('%d.%m.%Y') if d else 'Nicht bestimmbar'
    csrf=f'<input type="hidden" name="csrf" value="{esc(s["csrf"])}">'
    body='<section><h1>Arbeitsunfähigkeit</h1><p>Freiwillige, lokale Verwaltung. 546 Kalendertage je Blockfrist inklusive Lohnfortzahlung. Nur bestätigte bzw. erfasste AU-Zeiten zählen; keine automatische Anerkennung eines neuen Anspruchs. Krankenkasse entscheidet verbindlich.</p><p class="muted">Während einer AU werden alle betroffenen Tage in der Stundenerfassung als „Krank“ geführt. Die ursprünglichen Tagesbuchungen einschließlich Arbeitsstunden, Überstunden und LFZ werden gesichert und wiederhergestellt, sobald kein AU-Zeitraum den Tag mehr abdeckt.</p></section>'
    if sync_skipped: body+=f'<section class="warning">{int(sync_skipped)} Tage hatten bereits einen anderen gespeicherten Status in der Stundenerfassung und wurden nicht überschrieben. Bitte diese Tage dort prüfen.</section>'
    body+='<section><label for="au-icd-search">Vorhandene ICD-Codes suchen</label><input id="au-icd-search" maxlength="250" placeholder="z. B. M51.1" autocomplete="off"><p id="au-icd-results" aria-live="polite" class="muted">Übereinstimmungen sind Hinweise, keine medizinische Zuordnung.</p></section><script src="/au-icd.js" defer></script>'
    for g in groups:
        gid=g['id']; periods=[(a,b) for a,b,_ in g['periods']]; block=date.fromisoformat(g['block']) if g['block'] else min((a for a,b in periods),default=None); m=au_metrics(periods,block,today) if block else None
        block_status='Von Krankenkasse bestätigt' if g['block_confirmed'] and g['block'] else ('Vorläufig – manuell eingetragen' if g['block'] else 'Vorläufig – aus frühester AU abgeleitet')
        block_value=fmtdate(date.fromisoformat(g['block'])) if g['block'] else ''
        body+=f'<section class="au-group" data-au-id="{gid}" data-au-label="{esc(au_display_label(g))}" data-au-icd="{esc(g["icd"])}"><details id="au-{gid}" {"open" if gid==opened else ""}><summary>{esc(au_display_label(g))}</summary>'
        if g['icd']: body+=f'<p class="muted">ICD: {esc(g["icd"])}</p>'
        matches=au_match_groups(groups,g['icd'],gid)
        if matches: body+='<p class="warning">Gleiche ICD-Codes auch in: '+', '.join(esc(au_display_label(x)) for x in matches)+'. Bitte Zusammenhang und Blockfrist prüfen.</p>'
        if m is None: body+='<p>Blockfrist noch unbekannt. Bitte zuerst einen AU-Zeitraum hinzufügen oder den Beginn laut Krankenkasse eintragen.</p>'
        else: body+=f'<p>{block_status}</p><p>Blockfrist: {fmtdate(block)} – {fmtdate(m["end"])} · {"AU heute erfasst" if m["active"] else "Keine laufende AU erfasst"}</p><p><strong>{m["used"]} / 546 Kalendertage</strong> verbraucht · <strong>{m["remaining"]} Tage</strong> verbleibend (Schätzung)</p><progress value="{min(546,m["used"])}" max="546" style="width:100%"></progress><p>Voraussichtlich letzter Anspruchstag bei durchgehender AU: <strong>{fmtdate(m["due"])}</strong></p><p>Verbleibende Lohnfortzahlung im letzten erfassten AU-Zusammenhang (Schätzung): {m["lfz"]} Tage. Neue Erkrankungen während einer AU nicht als separaten zusätzlichen Anspruch ansetzen.</p>'
        if m and any(a<block or b>m['end'] for a,b in periods): body+='<p class="warning">Zeiträume außerhalb der Blockfrist: bitte getrennt mit der Krankenkasse klären. Kein automatischer Neustart.</p>'
        if g['rate'] is not None: body+=f'<p>Krankengeld laut Bescheid: <strong>{money(g["rate"])} täglich · {money(g["rate"]*30)} je vollem Monat</strong></p>'
        body+='<details><summary>Erkrankung / Blockfrist bearbeiten</summary>'+f'<form method="post" action="/au-gruppe">{csrf}<input type="hidden" name="gid" value="{gid}"><label>Bezeichnung (optional)</label><input name="label" maxlength="120" value="{esc(g["label"])}"><label>ICD-Codes (optional, durch Kommas trennen)</label><input name="icd" maxlength="250" placeholder="z. B. M51.1, M54.5" value="{esc(g["icd"])}"><p class="au-match muted" aria-live="polite"></p><label>Beginn der Blockfrist (optional)</label><input type="text" name="block" maxlength="10" placeholder="Automatisch aus AU" value="{block_value}"><p class="muted">Leer lassen für automatische Ableitung. Früher liegende AU-Zeiten können die tatsächliche Blockfrist verändern.</p><label><input type="checkbox" name="block_confirmed" value="1" {"checked" if g["block_confirmed"] and g["block"] else ""}> Beginn von Krankenkasse bestätigt (nur bei eingetragenem Datum)</label><label>Nettokrankengeld täglich laut Bescheid (optional, €)</label><input name="rate" inputmode="decimal" value="{g["rate"]/100 if g["rate"] is not None else ""}"><label><input type="checkbox" name="remind" value="1" {"checked" if g["remind"] else ""}> Telegram-Fristwarnungen aktivieren (ohne Diagnose)</label><p><button>Speichern</button></p></form></details>'
        body+='<h3>AU-Zeitraum hinzufügen</h3><p>Datum direkt eingeben, z. B. 19.08.2026 oder 19082026. Wochenenden und Feiertage zählen mit.</p>'
        body+=f'<form method="post" action="/au-zeitraum">{csrf}<input type="hidden" name="gid" value="{gid}"><label>AU von</label><input type="text" name="start" aria-label="AU von" maxlength="10" placeholder="TT.MM.JJJJ" required><label>AU bis einschließlich</label><input type="text" name="end" aria-label="AU bis einschließlich" maxlength="10" placeholder="TT.MM.JJJJ" required><label>Weitere ICD-Codes dieser AU (optional)</label><input name="icd" maxlength="250" placeholder="Nur bei Bedarf"><p class="au-match muted" aria-live="polite"></p><label><input type="checkbox" name="icd_confirm" value="1"> Bei Übereinstimmung mit anderer Gruppe trotzdem hier zuordnen</label><p><button>AU-Zeitraum hinzufügen</button></p></form><h3>Erfasste AU-Zeiträume</h3>'
        for a,b,pid in reversed(g['periods']):
            body+=f'<details><summary>{fmtdate(a)} – {fmtdate(b)} · {(b-a).days+1} Kalendertage</summary><form method="post" action="/au-zeitraum">{csrf}<input type="hidden" name="gid" value="{gid}"><input type="hidden" name="pid" value="{pid}"><label>Von</label><input type="text" name="start" maxlength="10" value="{fmtdate(a)}" required><label>Bis (einschließlich)</label><input type="text" name="end" maxlength="10" value="{fmtdate(b)}" required><p><button>Änderung speichern</button> <button name="delete" value="1" formnovalidate>Zeitraum löschen</button></p></form></details>'
        if len(groups)>1:
            opts=''.join(f'<option value="{x["id"]}">{esc(au_display_label(x))}</option>' for x in groups if x['id']!=gid)
            body+=f'<details><summary>Mit anderer Erkrankungsgruppe zusammenführen</summary><p>Alle AU-Zeiträume und ICD-Codes der ausgewählten Gruppe werden in diese Gruppe übernommen. Abweichende Blockfristen oder Krankengeldbeträge müssen vorher geklärt werden. Die andere Gruppe verschwindet aus der Übersicht.</p><form method="post" action="/au-merge">{csrf}<input type="hidden" name="gid" value="{gid}"><label>Andere Gruppe</label><select name="source" required><option value="">Bitte auswählen</option>{opts}</select><label><input type="checkbox" name="confirm" value="1" required> Ich habe den medizinischen Zusammenhang geprüft und möchte beide Gruppen zusammenführen.</label><p><button>Gruppen zusammenführen</button></p></form></details>'
        body+='</details></section>'
    body+=f'<section><details {"open" if not groups else ""}><summary>Erkrankung hinzufügen</summary><form method="post" action="/au-gruppe">{csrf}<label>Bezeichnung (optional)</label><input name="label" maxlength="120" placeholder="Sonst werden die ICD-Codes angezeigt"><label>ICD-Codes (optional, durch Kommas trennen)</label><input name="icd" maxlength="250" placeholder="z. B. M51.1, M54.5"><p class="au-match muted" aria-live="polite"></p><label>Beginn der Blockfrist (optional)</label><input type="text" name="block" maxlength="10" placeholder="Automatisch aus AU"><p class="muted">Bei Unsicherheit leer lassen. Der früheste AU-Beginn dient dann als vorläufige Grundlage.</p><label><input type="checkbox" name="block_confirmed" value="1"> Beginn von Krankenkasse bestätigt (nur bei eingetragenem Datum)</label><label>Nettokrankengeld täglich laut Bescheid (optional, €)</label><input name="rate" inputmode="decimal"><label><input type="checkbox" name="remind" value="1"> Telegram-Fristwarnungen aktivieren</label><p><button>Erkrankung anlegen</button></p></form></details></section>'
    with db() as c: days=[date.fromisoformat(x[0]) for x in c.execute("SELECT day FROM work_days WHERE user_id=? AND code='K' AND day<=? ORDER BY day",(uid,today.isoformat()))]
    runs=[]
    for d in days:
        if runs and d==runs[-1][1]+timedelta(days=1): runs[-1]=(runs[-1][0],d)
        else:runs.append((d,d))
    body+='<section><details><summary>Vorschläge aus der Stundenerfassung</summary><p>Nur gespeicherte K-Tage, keine automatische Überbrückung von Wochenenden oder Zuordnung. Bitte tatsächliche AU-Bescheinigungen prüfen und fehlende Kalendertage ergänzen.</p>'
    for a,b in reversed(runs[-100:]):
        if any(x<=a and y>=b for g in groups for x,y,_ in g['periods']):continue
        body+=f'<p>{fmtdate(a)} – {fmtdate(b)}</p>'
        if groups:
            options=''.join(f'<option value="{g["id"]}">{esc(au_display_label(g))}</option>' for g in groups)
            body+=f'<form method="post" action="/au-zeitraum">{csrf}<input type="hidden" name="start" value="{a}"><input type="hidden" name="end" value="{b}"><select name="gid" aria-label="Erkrankung">{options}</select><button>Zuordnen</button></form>'
    return page(body+'</details></section>',s,'/au')


CSS += """.ot-entry-wrap{margin:0 0 10px 0}.ot-entry{padding:7px 10px;background:#e8f1fc;border-radius:6px}.ot-amounts{padding:8px;background:#fff;border-radius:6px;font-size:14px;line-height:1.55}.ot-entry fieldset{min-width:0}.ot-entry summary{cursor:pointer}"""

CSS += '[hidden]{display:none!important}.day .ot-entry-wrap,.day .holiday-allocation,.day .entry-save{grid-column:1/-1;grid-row:auto}.day .entry-save{justify-self:end;min-height:44px;padding:8px 18px}.ot-entry-wrap{margin:0}.ot-entry{margin:7px 0;padding:10px}.ot-entry h3{margin:0 0 8px;font-size:15px}.ot-entry fieldset{margin:8px 0;padding:8px;border:1px solid #bdcfe4;border-radius:6px;min-width:0}.ot-entry input[type=checkbox]{width:auto}.ot-entry button{grid-row:auto;grid-column:auto;min-height:40px}.ot-block p{margin:5px 0}.ot-entry .ot-amounts{overflow-wrap:anywhere}.week-entry-day{padding:10px;border:1px solid #dce5ef;border-radius:8px;margin:12px 0}.week-entry-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.week-entry-fields input,.week-entry-fields select{width:100%;min-width:0}.week-bulk{margin:10px 0}'

ENTRY_OVERTIME_JS = '(() => {\n const zeroCodes=new Set([\'U\',\'K\',\'F\',\'X\',\'KK\']);\n const toMinutes=value=>{\n  const raw=String(value).trim();\n  if(!/^(?:[0-9]{1,2}(?:[.,][0-9]{1,4})?|[.,][0-9]{1,4})$/.test(raw))return null;\n  const [whole,fraction=\'\']=raw.replace(\',\',\'.\').split(\'.\');\n  const units=Number(whole||0)*10000+Number(fraction.padEnd(4,\'0\'));\n  const scaled=units*60, n=Math.round(scaled/10000);\n  return units<=240000 && n>=0 && n<=1440 && Math.abs(scaled-n*10000)<=100?n:null;\n };\n const toHours=n=>(n/60).toFixed(4).replace(/0+$/,\'\').replace(/\\.$/,\'\').replace(\'.\',\',\');\n const euro=x=>x.toLocaleString(\'de-DE\',{style:\'currency\',currency:\'EUR\'});\n const rows=panel=>Array.from(panel.querySelectorAll(\'.ot-blocks > fieldset.ot-block\'));\n const field=(block,key)=>block.querySelector(\'[data-ot="\'+key+\'"]\');\n const duration=block=>field(block,\'hours\');\n const read=(block,key)=>{const f=field(block,key);return f?(f.type===\'checkbox\'?(f.checked?\'1\':\'0\'):f.value):\'0\';};\n const basic=(row,key)=>row.querySelector(\'[data-entry-field="\'+key+\'"], [name="\'+key+\'"]\');\n const controls=row=>({code:basic(row,\'code\'),hours:basic(row,\'hours\'),extra:basic(row,\'extra\'),lfz:basic(row,\'lfz\'),holiday_pay:basic(row,\'holiday_pay\')});\n const panels=row=>Array.from(row.querySelectorAll(\'.ot-entry\'));\n function cloneBlock(b,reset=false){\n  const copy=b.cloneNode(true), source=b.querySelectorAll(\'[data-ot]\'), dest=copy.querySelectorAll(\'[data-ot]\');\n  copy.querySelector(\'.ot-preset-status\')?.remove();\n  source.forEach((f,i)=>{dest[i].value=f.value;if(f.type===\'checkbox\')dest[i].checked=f.checked;});\n  if(reset){\n   let p=field(copy,\'paid\');\n   if(p.tagName===\'SELECT\') {const cb=document.createElement(\'input\');cb.type=\'checkbox\';cb.value=\'1\';cb.dataset.ot=\'paid\';const label=p.previousElementSibling;if(label?.tagName===\'LABEL\'){p.replaceWith(cb);label.prepend(cb,document.createTextNode(\' \'));}else p.replaceWith(cb);p=cb;copy.querySelector(\'.ot-legacy-note\')?.remove();}\n   p.checked=b.closest(\'.ot-entry\').dataset.defaultPaid===\'1\';\n   for(const k of [\'premium\',\'night\',\'sunday\',\'holiday\',\'night_cap\',\'day_cap\',\'tax_base\'])if(field(copy,k))field(copy,k).value=k===\'tax_base\'?\'\':\'0\';\n   if(field(copy,\'premium\'))field(copy,\'premium\').value=b.closest(\'.ot-entry\').dataset.defaultPremium||\'0\';\n   for(const detail of copy.querySelectorAll(\'details\'))detail.open=false;\n  }\n  return copy;\n }\n function preview(panel,bs,values,valid){\n  const out=panel.querySelector(\'.ot-amounts\'), rate=Number(panel.dataset.rate);\n  const weighted=panel.querySelector(\'.ot-weighted\');\n  const pct=(b,k)=>Number(read(b,k).replace(\',\',\'.\')||0);\n  const time=bs.reduce((sum,b,i)=>sum+(values[i]||0)*(1+[\'premium\',\'night\',\'sunday\',\'holiday\'].reduce((z,k)=>z+pct(b,k),0)/100),0);\n  weighted.textContent=valid?\'Zeitwert inkl. Zuschläge: \'+toHours(time)+\' h (Basis: \'+toHours(values.reduce((a,b)=>a+b,0))+\' h)\':\'Zeitwert: bitte Zeitblöcke prüfen.\';\n  if(panel.dataset.rate===\'\' || !valid){out.textContent=\'Betragsvorschau: \'+(panel.dataset.rate===\'\'?\'Überstunden-Stundensatz fehlt.\':\'Bitte Zeitblöcke prüfen.\');return;}\n  let basic=0,premium=0,net=0,soka=0;\n  bs.forEach((b,i)=>{\n   const num=k=>Number(read(b,k).replace(\',\',\'.\')||0), h=values[i]/60, base=rate/100, z=base*(num(\'premium\')+num(\'night\')+num(\'sunday\')+num(\'holiday\'))/100;\n   const taxbase=num(\'tax_base\'), nightcap=num(\'night_cap\'),daycap=num(\'day_cap\');\n   const exempt=(pct,cap)=>taxbase>0&&cap>0?Math.min(taxbase,50)*Math.min(base*pct/100/taxbase,cap/100):0;\n   const tf=exempt(num(\'night\'),nightcap)+exempt(daycap===125||daycap===150?num(\'sunday\')+num(\'holiday\'):num(\'sunday\'),daycap);\n   const paid=read(b,\'paid\');basic+=h*base;premium+=h*z;\n   if(paid===\'1\'||paid===\'legacy_net\')net+=h*(base+z);\n   if(paid===\'1\'||paid===\'legacy_soka\')soka+=h*(base+z-tf);\n   let line=b.querySelector(\'.ot-block-value\');if(!line){line=document.createElement(\'p\');line.className=\'ot-block-value\';b.append(line);}\n   line.textContent=\'Wert: \'+euro(h*(base+z))+\' · Zur Lohnauszahlung: \'+euro(paid===\'1\'||paid===\'legacy_net\'?h*(base+z):0);\n  });\n  out.textContent=\'Stundenlohn: \'+euro(rate/100)+\' · Grundbetrag: \'+euro(basic)+\' · Zuschlag: \'+euro(premium)+\' · Gesamtwert: \'+euro(basic+premium)+\' · Brutto für Nettolohn: \'+euro(net)+\' · SOKA-Brutto: \'+euro(soka);\n }\n function syncPanel(panel,target){\n  const prev=Number(panel.dataset.target), bs0=rows(panel);\n  // Single block follows the entered total. Multiple existing blocks remain editable and must sum to the new total.\n  if(target>0 && target!==prev && (bs0.length===1 || prev===0)){\n   // When re-entering after zero, retain a multi-block draft if its sum still matches.\n   const oldSum=bs0.reduce((sum,b)=>sum+(toMinutes(duration(b).value)||0),0);\n   if(bs0.length===1){\n    const first=bs0[0];duration(first).value=toHours(Math.min(target,1440));let left=target-1440,last=first;\n    while(left>0){const copy=cloneBlock(first);duration(copy).value=toHours(Math.min(left,1440));last.after(copy);last=copy;left-=1440;}\n   }else if(oldSum!==target){ /* keep the existing split so the user can correct it */ }\n  }\n  panel.dataset.target=String(target);panel.hidden=!target;panel.querySelector(\'.ot-target\').textContent=toHours(target)+\' h\';\n  const bs=rows(panel), values=bs.map(b=>toMinutes(duration(b).value)), sum=values.reduce((a,b)=>a+(b||0),0);\n  let valid=values.every(n=>n!==null&&n>0)&&sum===target;\n  bs.forEach((b,i)=>{\n   b.querySelector(\'legend\').textContent=\'Zeitblock \'+(i+1);\n   b.querySelectorAll(\'[data-ot]\').forEach(x=>{x.name=x.dataset.ot+\'_\'+i;x.disabled=!target;});\n   const f=duration(b);f.id=\'ot-hours-\'+panel.closest(\'[data-entry-day]\').dataset.entryDay+\'-\'+panel.dataset.kind+\'-\'+i;\n   b.querySelector(\'label[for]\').htmlFor=f.id;\n   f.setCustomValidity(!target?\'\':values[i]===null||values[i]===0?\'Gültige Stunden in ganzen Minuten eingeben.\':i===0&&sum!==target?\'Summe muss \'+toHours(target)+\' h ergeben.\':\'\');\n   for(const k of [\'premium\',\'night\',\'sunday\',\'holiday\']){const f=field(b,k);if(f){const raw=f.value.trim(),n=Number(raw.replace(\',\',\'.\'));f.setCustomValidity(!target||(/^[0-9]{1,4}(?:[.,][0-9]{1,2})?$/.test(raw)&&n>=0&&n<=1000)?\'\':\'Zuschlag zwischen 0 und 1000 % eingeben (max. zwei Nachkommastellen).\');}}\n   const taxBase=field(b,\'tax_base\'), nightCap=field(b,\'night_cap\'),dayCap=field(b,\'day_cap\');\n   if(taxBase)taxBase.setCustomValidity(target&&(Number(read(b,\'night_cap\'))||Number(read(b,\'day_cap\')))&&!Number(read(b,\'tax_base\'))?\'Bestätigten Grundlohn eingeben.\':\'\');\n   if(nightCap)nightCap.setCustomValidity(target&&Number(read(b,\'night_cap\'))&&!Number(read(b,\'night\').replace(\',\',\'.\'))?\'Nachtzuschlag fehlt.\':\'\');\n   if(dayCap){const cap=Number(read(b,\'day_cap\'));dayCap.setCustomValidity(target&&((cap===50&&!Number(read(b,\'sunday\').replace(\',\',\'.\')))||([125,150].includes(cap)&&!Number(read(b,\'holiday\').replace(\',\',\'.\'))))?\'Sonn-/Feiertagszuschlag fehlt.\':\'\');}\n   for(const x of b.querySelectorAll(\'[data-ot]\'))if(target&&!x.validity.valid)valid=false;\n   if(target && panel.dataset.rate===\'\' && [\'paid\',\'premium\',\'night\',\'sunday\',\'holiday\',\'night_cap\',\'day_cap\',\'tax_base\'].some(k=>![\'0\',\'\'].includes(read(b,k))))valid=false;\n   const split=b.querySelector(\'[data-ot-action="split"]\'), remove=b.querySelector(\'[data-ot-action="remove"]\');\n   split.disabled=!target||!(values[i]>1);remove.disabled=!target||bs.length<2;\n  });\n  panel.querySelector(\'[data-ot-action="add"]\').disabled=!target||!values.some(n=>n>1);\n  panel.querySelector(\'.ot-duration\').textContent=\'Aufgeteilt: \'+toHours(sum)+\' / \'+toHours(target)+\' h\'+(valid?\'\':\' – bitte korrigieren\');\n  if(target)preview(panel,bs,values,valid);\n  return !target||valid;\n }\n function sync(row){\n  const c=controls(row), w=row.querySelector(\'.ot-entry-wrap\');\n  const hours=zeroCodes.has(c.code.value)?0:toMinutes(c.hours.value), extra=toMinutes(c.extra.value);\n  c.hours.setCustomValidity(hours===null?\'Gültige Arbeitsstunden eingeben.\':\'\');\n  c.extra.setCustomValidity(extra===null?\'Gültige Überstunden eingeben.\':hours!==null&&hours+extra>1440?\'Maximal 24 Stunden pro Tag.\':\'\');\n  const manual=c.code.value===\'KK\'?0:(extra||0);\n  const holiday=w.dataset.holiday===\'1\'&&c.code.value===\'\'&&hours?((c.holiday_pay?.checked?0:hours)+Math.floor((hours*Number(w.dataset.holidayPct)+50)/100)):0;\n  let valid=hours!==null&&extra!==null&&hours+extra<=1440;\n  for(const panel of panels(row))if(!syncPanel(panel,panel.dataset.kind===\'manual\'?manual:holiday))valid=false;\n  return valid;\n }\n function serialize(row){\n  const c=controls(row), item={snapshot:row.querySelector(\'.ot-entry-wrap\').dataset.snapshot,code:c.code.value,hours:c.hours.value,extra:c.extra.value,lfz:c.lfz.value,holiday_pay:c.holiday_pay?.checked?\'1\':\'0\',manual:[],holiday:[]};\n  for(const panel of panels(row))if(!panel.hidden)item[panel.dataset.kind]=rows(panel).map(b=>Object.fromEntries(Array.from(b.querySelectorAll(\'[data-ot]\')).map(f=>[f.dataset.ot,read(b,f.dataset.ot)])));\n  return item;\n }\n function mark(row){const sel=row.querySelector(\'[name="days"]\');if(sel)sel.checked=true;}\n const init=()=>{\n  for(const form of document.querySelectorAll(\'form[data-entry-form]\')){\n   if(form.dataset.otReady)continue;form.dataset.otReady=\'1\';form.noValidate=true;\n   // The nested controls are serialized into a single validated JSON field, not separate requests.\n   form.addEventListener(\'formdata\',e=>{for(const f of form.querySelectorAll(\'[data-ot]\'))e.formData.delete(f.name);});\n   const entries=form.matches(\'[data-entry-day]\')?[form]:Array.from(form.querySelectorAll(\'[data-entry-day]\'));\n   for(const row of entries){\n    sync(row);\n    row.addEventListener(\'input\',e=>{if(e.target.name!==\'days\')mark(row);sync(row);});\n    row.addEventListener(\'change\',e=>{\n     if(e.target.name===\'days\')return;\n     if(e.target===basic(row,\'code\') && form.dataset.entryForm===\'week\'){\n      const h=basic(row,\'hours\');h.value=zeroCodes.has(e.target.value)?\'0\':h.dataset.default;\n     }\n     mark(row);sync(row);\n    });\n    row.addEventListener(\'click\',e=>{\n     const button=e.target.closest(\'button[data-ot-action]\');if(!button)return;\n     const panel=button.closest(\'.ot-entry\'), bs=rows(panel), action=button.dataset.otAction;\n     let b=button.closest(\'fieldset.ot-block\');if(action===\'add\')b=bs.reduce((best,x)=>(toMinutes(duration(x).value)||0)>(toMinutes(duration(best).value)||0)?x:best,bs[0]);\n     if(!b)return;\n     if(action===\'preset\'){const f=field(b,button.dataset.otKey);if(f&&panel.dataset.kind===\'manual\'){f.value=button.dataset.otValue;f.dispatchEvent(new Event(\'input\',{bubbles:true}));let status=b.querySelector(\'.ot-preset-status\');if(!status){status=document.createElement(\'p\');status.className=\'ot-preset-status\';status.setAttribute(\'role\',\'status\');b.append(status);}status.textContent=\'Vorgabe übernommen: \'+button.dataset.otValue.replace(\'.\',\',\')+\' % Zuschlag.\';mark(row);sync(row);}return;}\n     const n=toMinutes(duration(b).value);if(n===null||!n)return;\n     if((action===\'split\'||action===\'add\')&&n>1){\n      const copy=cloneBlock(b,action===\'add\');duration(b).value=toHours(Math.ceil(n/2));duration(copy).value=toHours(Math.floor(n/2));b.after(copy);\n     }else if(action===\'remove\'&&bs.length>1){\n      const other=bs[bs.indexOf(b)-1]||bs[1], otherN=toMinutes(duration(other).value);\n      if(otherN===null||otherN+n>1440){alert(\'Der Nachbarblock darf höchstens 24 Stunden enthalten. Bitte zuerst die Dauer anpassen.\');return;}\n      duration(other).value=toHours(otherN+n);b.remove();\n     }\n     mark(row);sync(row);\n    });\n   }\n  }\n };\n document.addEventListener(\'submit\',e=>{\n  const form=e.target;if(!form.matches(\'form[data-entry-form]\'))return;\n  const isWeek=form.dataset.entryForm===\'week\';\n  const selected=isWeek?Array.from(form.querySelectorAll(\'[data-entry-day]\')).filter(r=>r.querySelector(\'[name="days"]\').checked):[form];\n  if(!selected.length){e.preventDefault();e.stopImmediatePropagation();alert(\'Bitte mindestens einen Tag auswählen.\');return;}\n  const data={};\n  for(const row of selected){\n   if(!sync(row)){\n    e.preventDefault();e.stopImmediatePropagation();const invalid=Array.from(row.querySelectorAll(\'input,select\')).find(x=>!x.disabled&&!x.validity.valid);\n    if(invalid){const detail=invalid.closest(\'details\');if(detail)detail.open=true;invalid.reportValidity();}else alert(\'Bitte Stunden, Zuschläge und Stundensatz der Zeitblöcke prüfen.\');return;\n   }\n   data[row.dataset.entryDay]=serialize(row);\n  }\n  form.elements.namedItem(\'entry_blocks\').value=JSON.stringify(isWeek?data:data[form.dataset.entryDay]);\n },true);\n document.addEventListener(\'sm-overtime-refresh\',init);init();\n})();\n'

CSS += '.ot-premiums{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}.ot-premiums input{width:100%;min-width:0}.ot-block-value{font-size:13px;font-weight:600}.ot-entry label{font-size:14px}.ot-entry input[type=checkbox]{width:20px;min-height:20px;vertical-align:middle;flex-shrink:0}.ot-entry button[data-ot-action]{padding:7px 10px}.ot-entry-wrap:has(.ot-entry:not([hidden])){margin-top:5px}.day .ot-entry-wrap:not(:has(.ot-entry:not([hidden]))){display:none}.week-entry-day h3 label{display:flex;align-items:center;gap:6px}'

CSS += '.ot-premiums > div{display:flex;flex-direction:column;justify-content:space-between}.ot-block button:disabled,.ot-entry button:disabled{opacity:.5}.ot-entry label:has([data-ot="paid"][type="checkbox"]){display:flex;align-items:flex-start;gap:7px}.ot-entry input[data-ot="paid"][type="checkbox"]{margin-top:2px}'

CSS += '.ot-premiums label{display:block}.ot-premiums label input{display:block;margin-top:3px;min-height:44px;font-size:16px}'
