import React, { useState as state, useEffect as effect, useRef } from "react";
import {
  Phone, PhoneOff, PackageCheck,
  Send,
  LogOut,
  ShieldCheck,
  Plus,
  MessageCircle,
  ArrowUpRight,
  Clock3,
  Search,
  Headset,
  ChevronRight,
} from "lucide-react";
import { createRoot } from "react-dom/client";
import "./style.css";

const reasons = {
  CUSTOMER_NOT_REACHABLE: "Unreachable",
  ADDRESS_ISSUE: "Address issue",
  FUTURE_DELIVERY_REQUESTED: "Later delivery",
  COD_NOT_READY: "Cash unavailable",
  CUSTOMER_REFUSED: "Refused",
};
const eventNames = {
  received:"Failed delivery received", bot:"Agent message", customer:"Customer reply",
  ops:"Operator message", extraction:"Detected action and state", intent:"Saved TMS request",
  attempt:"TMS request attempt", http:"TMS HTTP error", uncertain:"Response lost or invalid",
  retry:"Retry after backoff", "reconciled":"Verified in TMS history · repeat write avoided", "timeline match":"Already in shipment history?",
  takeover:"Operator took control", released:"Automation resumed", unanswered:"No reply after reminder",
  "payment-mode":"Payment change", rto:"Return to origin", reattempt:"New attempt", address:"Address update",
  "Demo call":"Simulated call", "Demo result":"Simulation result",
};
const eventTitle = k => eventNames[k] || k.charAt(0).toUpperCase()+k.slice(1);
const langs = { en: "English", hi: "हिन्दी", hinglish: "Hinglish", ta: "தமிழ்" };
const label = (x) => reasons[x] || langs[x] || x.replaceAll("_", " ");
const time = (x) =>
  new Date(x * 1000).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  });
const chatId = location.hash.slice(1);
let password = "";
async function api(path, data) {
  const r = await fetch("/api/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + password,
    },
    body: JSON.stringify(data),
  });
  if (!r.ok)
    throw Error(
      r.status === 401
        ? "Check the desk password."
        : (await r.json()).detail || "Request failed",
    );
  return r.json();
}
function useLive(path) {
  const [data, set] = state(null),
    [error, fail] = state("");
  const load = () =>
    api(path)
      .then((d) => {
        set(d);
        fail("");
      })
      .catch((e) => fail(e.message));
  effect(() => {
    let active=true;
    const poll=()=>api(path).then(result=>{if(active){set(result);fail("")}}).catch(e=>{if(active)fail(e.message)});
    poll();
    let id = setInterval(poll, 4000);
    return () => {active=false;clearInterval(id)};
  }, [path]);
  return [data, load, error];
}
function Logo() {
  return (
    <div className="flex gap-3 items-center">
      <span className="logo">
        <PackageCheck size={23} />
      </span>
      <b className="text-xl tracking-tight">
        Rescue<span className="text-orange-500">.</span>
      </b>
    </div>
  );
}
function Login({ enter }) {
  const [error, fail] = state("");
  return (
    <main className="grid md:grid-cols-2 min-h-screen">
      <section className="intro">
        <Logo />
        <div>
          <p className="eyebrow">DELLIVERY &nbsp; / &nbsp; LAST MILE</p>
          <h1>
            Give every
            <br />
            delivery a<br />
            <em>second chance.</em>
          </h1>
        </div>
        <div className="flex items-center gap-3">
          <MessageCircle /> Customer chat &nbsp; · &nbsp; Operations desk
        </div>
      </section>
      <form
        className="login"
        onSubmit={async (e) => {
          e.preventDefault();
          password = e.target.password.value;
          try {
            await api("ops");
            enter(true);
          } catch (err) {
            fail(err.message);
          }
        }}
      >
        <Headset size={34} color="#147365" />
        <h2 className="text-3xl font-bold mt-6">Desk sign in</h2>
        <p className="mb-8 mt-2 text-slate-500">
          Review failed attempts and help customers.
        </p>
        <label>
          Operations password
          <input
            className="w-full mt-2 mb-4"
            name="password"
            type="password"
            required
            autoComplete="current-password"
          />
        </label>
        <button className="w-full">
          Open workspace <ChevronRight size={17} />
        </button>
        <p role="alert">{error}</p>
      </form>
    </main>
  );
}
function Composer({ send }) {
  const [busy, set] = state(false),
    [error, fail] = state("");
  return (
    <form
      className="p-3 bg-white border-t"
      onSubmit={async (e) => {
        e.preventDefault();
        const input = e.target.text;
        if (!input.value.trim() || busy) return;
        set(true);
        fail("");
        try {
          await send(input.value);
          input.value = "";
        } catch (err) {
          fail(err.message);
        } finally {
          set(false);
        }
      }}
    >
      <div className="flex gap-2">
        <input
          className="flex-1 min-w-0"
          placeholder={busy ? "Waiting for reply…" : "Type a message"}
          name="text"
          maxLength="800"
          disabled={busy}
        />
        <button aria-label="Send message" disabled={busy}>
          <Send size={18} />
        </button>
      </div>
      <p role="alert">{error}</p>
    </form>
  );
}
function Thread({ events, customer }) {
  const ref = useRef();
  effect(() => {
    ref.current.scrollTop = ref.current.scrollHeight;
  }, [events.length]);
  return (
    <div className="thread" ref={ref}>
      {events
        .filter((x) => ["customer", "bot", "ops"].includes(x.kind))
        .map((x, i) => (
          <div
            key={i}
            className={
              "bubble " + ((x.kind === "customer") === customer ? "mine" : "")
            }
          >
            <small>
              {x.kind === "ops"
                ? "Delivery desk"
                : x.kind === "bot"
                  ? "Dellivery"
                  : customer
                    ? "You"
                    : "Customer"}
            </small>
            {x.value}
            <time>{time(x.at)}</time>
          </div>
        ))}
    </div>
  );
}
const menus = {
  en:["Try delivery again","Return my order","Stop contacting me","Choose a delivery day","Choose a time","Morning","Afternoon","Evening","Confirm","Change","Delivery follow-up"],
  hi:["फिर से डिलीवरी","ऑर्डर वापस करें","संपर्क बंद करें","दिन चुनें","समय चुनें","सुबह","दोपहर","शाम","पुष्टि करें","बदलें","डिलीवरी के बारे में कॉल"],
  hinglish:["Dobara delivery","Order wapas karein","Contact band karein","Din chunein","Time chunein","Subah","Dopahar","Shaam","Confirm karein","Badlein","Delivery ke baare mein call"],
  ta:["மீண்டும் டெலிவரி","ஆர்டரைத் திருப்பி அனுப்பு","தொடர்பை நிறுத்து","தேதியைத் தேர்ந்தெடுங்கள்","நேரத்தைத் தேர்ந்தெடுங்கள்","காலை","மதியம்","மாலை","உறுதி செய்","மாற்று","டெலிவரி பற்றிய அழைப்பு"]
};
function VoiceDemo({d,load,path}) {
  const stage=d.call, ring=stage==="ringing", [busy,setBusy]=state(false), [hint,setHint]=state("");
  async function press(key) {
    if (busy) return;
    setBusy(true);
    try { await api(path+"/call",{stage,key}); }
    catch { setHint("Call status changed. Refreshing…"); }
    finally { await load(); setBusy(false); }
  }
  effect(()=>{
    const delay=stage==="ready"?8000:Math.max(250,d.due*1000-Date.now()+200);
    const timer=setTimeout(()=>press(stage==="ready"?"start":"tick"),delay);
    return ()=>clearTimeout(timer);
  },[stage,d.due]);
  function content(lang) {
    const m=menus[lang]||menus.en;
    if(stage==="date")return [m[3],d.dates.map((day,i)=>[String(i+1),day])];
    if(stage==="slot")return [m[4],[["1",m[5]],["2",m[6]],["3",m[7]]]];
    if(stage==="confirm")return [lang==="en"?d.english:d.readback,[["1",m[8]],["0",m[9]]]];
    return [m[10],[["1",m[0]],["2",m[1]],["9",m[2]]]];
  }
  function speak() {
    const synth=window.speechSynthesis;
    if(!synth){setHint("Audio unavailable · use the keypad");return;}
    const code={hi:"hi",ta:"ta",hinglish:"hi",en:"en"}[d.lang];
    const voices=synth.getVoices();
    const native=voices.find(v=>v.lang.startsWith(code));
    const fallback=!native && code!=="en";
    const [title,buttons]=content(fallback?"en":d.lang);
    const line=new SpeechSynthesisUtterance(title+". "+buttons.map(([k,v])=>k+". "+v).join(". "));
    line.lang=fallback?"en-IN":code+"-IN";
    if(native)line.voice=native;
    setHint(fallback?"English audio · local voice unavailable":"");
    line.onerror=()=>setHint("Audio unavailable · use the keypad");
    synth.cancel();synth.speak(line);
  }
  const waiting=["ready","waiting"].includes(stage);
  effect(()=>{
    if(!waiting&&!ring)speak();
    return ()=>window.speechSynthesis?.cancel();
  },[stage]);
  if(waiting)return <p className="text-center text-xs bg-teal-50 p-2">Call simulation · {stage==="ready"?"Waiting for a reply before reminding…":"Reminder sent · agent will call shortly"}</p>;
  const [title,buttons]=content(d.lang);
  return <section role="dialog" aria-label="Simulated delivery call" style={{background:"linear-gradient(155deg,#082b36,#075f57)",position:"fixed",inset:0,margin:"auto",maxWidth:520,zIndex:30,color:"white",overflowY:"auto"}}>
    <div className="min-h-full flex flex-col items-center justify-center gap-5 py-10 px-6 text-center">
      <p className="text-xs tracking-widest text-teal-100">SIMULATED CALL · NO PHONE CHARGES</p>
      <div className={"rounded-full bg-teal-600 p-6 ring-8 ring-teal-500/25 "+(ring?"animate-pulse":"")}><Phone size={38}/></div>
      <h2 className="text-3xl font-bold">Dellivery Rescue</h2>
      <p aria-live="polite">{ring?"Incoming call · We missed your reply":title}</p>
      {!ring && <div className="grid gap-2 w-full max-w-xs">{buttons.map(([key,value])=><button key={key} disabled={busy} onClick={()=>press(key)} className="!bg-white/10 border border-white/25 !justify-start"><b className="rounded-full bg-white text-teal-900 w-8 h-8 grid place-items-center">{key}</b> {value}</button>)}</div>}
      {hint&&<small>{hint}</small>}
      <div className="flex gap-4">
        <button className="!bg-red-600" disabled={busy} onClick={()=>press("end")}><PhoneOff size={18}/>{ring?"Decline":"Hang up"}</button>
        {ring?<button className="!bg-emerald-600" disabled={busy} onClick={()=>press("answer")}><Phone size={18}/>Answer</button>:<button onClick={speak}>Replay audio</button>}
      </div>
    </div>
  </section>
}

function Chat() {
  const path = "chat/" + chatId,
    [d, load, error] = useLive(path);
  if (!d) return <p>{error || "Opening chat…"}</p>;
  return (
    <main className="phone">
      <header>
        <div className="logo">
          <PackageCheck />
        </div>
        <div>
          <b>Dellivery · {d.brand}</b>
          <div className="text-xs opacity-80">{d.awb}</div>
        </div>
        <ShieldCheck className="ml-auto" />
      </header>
      <Thread events={d.events} customer />
      {d.call&&!d.blocked&&<VoiceDemo d={d} load={load} path={path}/>}
      {d.result&&<p className="p-2 text-sm text-center">Demo call · {label(d.result)}</p>}
      {error}
      <div className="text-center text-xs py-2 bg-white">
        {d.blocked
          ? "Messages stopped"
          : "Never share an OTP or bank PIN. Reply STOP to opt out."}
      </div>
      {!d.blocked && (
        <Composer
          send={async (text) => {
            await api(path, { text });
            await load();
          }}
        />
      )}
    </main>
  );
}
function Detail({ item, reload }) {
  const path = "ops/" + item.id,
    [d, load, error] = useLive(path),
    [timeline, show] = state(false);
  if (!d) return <p>{error || "Opening…"}</p>;
  const taken = d.state === "human_takeover";
  async function act(a, text = a) {
    await api(path + "/" + a, { text });
    await load();
    reload();
  }
  return (
    <section className="detail min-w-0">
      <div className="flex flex-wrap items-center justify-between p-4 gap-2 border-b">
        <div>
          <b>{item.awb}</b>
          <p className="text-xs text-slate-500">
            {item.brand} · {label(item.lang)}
            {d.policy && <small>{d.policy.tone} · {d.policy.languages.map(label).join(", ")}<br/>{d.policy.actions.map(eventTitle).join(" · ")}</small>}
          </p>
        </div>
        <a
          className="flex gap-1 items-center"
          target="_blank"
          rel="noreferrer"
          href={"/#" + item.id}
        >
          Customer chat <ArrowUpRight size={15} />
        </a>
        {!d.blocked && !["closed_refused", "writing"].includes(d.state) && (
          <button
            onClick={() =>
              act(taken ? "release" : "take").catch((e) => alert(e.message))
            }
          >
            <Headset size={16} />
            {taken ? "Release" : "Take over"}
          </button>
        )}
      </div>
      <div className="flex items-center gap-3 px-4 py-2">
        <button
          className={"tab " + (!timeline ? "on" : "")}
          onClick={() => show(false)}
        >
          Conversation
        </button>
        <button
          className={"tab " + (timeline ? "on" : "")}
          onClick={() => show(true)}
        >
          <Clock3 size={15} />
          Timeline
        </button>
        {d.call&&<span className="text-xs text-teal-700 flex gap-1"><Phone size={14}/> {label(d.call)}</span>}
        <span className="ml-auto text-xs">IST</span>
      </div>
      {error}
      {d.handover && <details key={item.id} className="px-4 py-2 border-y bg-slate-50 text-sm">
        <summary className="cursor-pointer font-semibold">Handover · {label(item.reason)} · {label(item.lang)}</summary>
        <p className="my-1">{d.handover.next}</p>
        <small>Attempt {d.handover.attempt || "—"} · {d.handover.method} · {label(d.handover.action)} · {d.handover.write}</small>
        <small>Collected fields · {d.handover.collected.map(k=>k==="line1"?"address":label(k)).join(", ") || "None"}</small>
      </details>}
      {d.attention_reason && <div className="px-4 py-2 bg-amber-50 text-amber-900 text-sm">{d.attention_reason}</div>}
      {timeline ? (
        <div className="overflow-auto px-5">
          {d.writes?.map((w,i)=><div key={i} className="py-2 text-sm">
            {eventTitle(w.action)} · {w.status} · {w.attempts} submission cycles
            {w.due && " · Next retry "+new Date(w.due*1000).toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})+" IST"}
          </div>)}
          {d.events.map((x, i) => (
            <div key={i} className="border-t py-3 break-words">
              <time>{time(x.at)}</time>
              <b>{eventTitle(x.kind)}</b> &nbsp;{x.kind==="http" ? x.value+" · "+(x.value===429?"Rate limited":x.value>=500?"Server error":"Request rejected") : String(x.value)}
            </div>
          ))}
        </div>
      ) : (
        <Thread events={d.events} customer={false} />
      )}
      {taken && !d.blocked && <Composer send={(text) => act("send", text)} />}
    </section>
  );
}
function Demo({ done }) {
  const [error, fail] = state(""),
    [busy, set] = state(false);
  return (
    <form
      className="flex flex-wrap gap-2 py-4"
      onSubmit={async (e) => {
        e.preventDefault();
        set(true);
        try {
          done(
            (await api("demo", Object.fromEntries(new FormData(e.target))))
              .conversation_id,
          );
        } catch (err) {
          fail(err.message);
        } finally {
          set(false);
        }
      }}
    >
      {Object.entries({ reason: reasons, language: langs, brand: {"":"TMS brand","Mango Demo":"Mango · warm · EN/HI/Hinglish","Lotus Demo":"Lotus · neutral · TA/EN · no prepaid"} }).map(([k, obj]) => (
        <select name={k} key={k} aria-label={k}>
          {Object.entries(obj).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      ))}
      <label className="flex items-center gap-2 text-sm"><input name="simulate" type="checkbox" value="true"/> Simulate follow-up call</label>
      <button disabled={busy}>
        {busy ? "Creating…" : "Create sandbox NDR"}
      </button>
      <p role="alert">{error}</p>
    </form>
  );
}
function Lab(){
  const [report,show]=state(null), [busy,wait]=state(false);
  async function run(scenario){
    wait(true);show(null);
    try{show(await api("simulate/"+scenario,{}))}
    catch(e){show({error:e.message})}
    finally{wait(false)}
  }
  return <details className="mt-3 text-sm">
    <summary className="cursor-pointer font-semibold">Test a failure · isolated simulation</summary>
    <p className="my-2">Synthetic shipment and in-memory TMS. No customer messages or saved changes.</p>
    <div className="flex flex-wrap gap-2">{Object.entries({lost:"Lost acknowledgement",500:"HTTP 500",duplicate:"Duplicate submission",pincode:"Unserved PIN",silence:"No reply"}).map(([k,v])=>
      <button type="button" key={k} disabled={busy} onClick={()=>run(k)}>{v}</button>)}</div>
    <div aria-live="polite" className="my-2">{busy?"Running…":report?.error || (report && <>
      <b>{report.result}</b> · {report.posts} POST · {report.reads} GET · {report.effects} booking(s) · {report.reminders} reminder(s)
      <ol>{report.events.map((x,i)=><li key={i}>{eventTitle(x.kind)} {String(x.value)}</li>)}</ol>
    </>)}</div>
  </details>
}
function Recovery({data}) {
  if (!data?.stages) return null;
  const {stages,exposure,verified,self_service,within_budget} = data;
  const inr = v => "₹"+v.toLocaleString("en-IN");
  return <details className="bg-white border rounded-xl px-4 py-3 mt-3 text-sm">
    <summary className="cursor-pointer font-semibold">Recovery funnel &amp; business impact · {stages.Rescued} rescues
      {within_budget!==null && <span className={within_budget?"text-teal-700":"text-amber-800"}> · {within_budget?"Within":"Above"} ₹10 per rescue</span>}
    </summary>
    <div className="grid md:grid-cols-2 gap-6 pt-4">
      <div>{Object.entries(stages).map(([k,v])=><div key={k} className="flex items-center gap-3 mb-2">
        <span className="w-28">{k}</span>
        <div className="flex-1 h-2 bg-slate-100 rounded-full"><div className="bg-teal-600 h-2 rounded-full" style={{width:(100*v/Math.max(1,stages.Cases))+"%"}}/></div>
        <b>{v}</b>
      </div>)}</div>
      <div><small>Potential return freight exposure</small>
        <b className="text-xl">{inr(exposure[0])} – {inr(exposure[1])}</b>
        <p className="text-xs text-slate-600 mt-1 mb-3">At ₹150–200 per case if every rescue prevents a return. Delivery and savings remain unverified.</p>
        <p>{self_service} resolved without operator intervention</p>
        <p>{verified} cases verified against TMS history after uncertain writes</p>
        <small>Counts include replay sessions. Returns count as accepted, opt-outs are excluded from confirmations.</small>
      </div>
    </div>
  </details>
}

function Desk({ exit }) {
  const [scope, limit] = state({source:"", start:"", end:""}),
    [d, load, error] = useLive("ops?"+new URLSearchParams(scope)),
    [prioritize, sortQueue]=state(false),
    [filters, set] = state({}),
    [id, select] = state(""),
    [demo, toggle] = state(false),
    [search, find] = state("");
  effect(() => {
    if (!id && d?.cases.length) select(d.cases[0].id);
  }, [id, d]);
  if (!d) return <p>{error || "Loading desk…"}</p>;
  const list = d.cases.filter(
    (c) =>
      c.awb.toLowerCase().includes(search.toLowerCase()) &&
      Object.entries(filters).every(([k, v]) => !v || c[k] === v),
  );
  if(prioritize) list.sort((a,b)=>(b.priority?.rank||0)-(a.priority?.rank||0));
  const item = list.find((c) => c.id === id) || list[0];
  return (
    <>
      <header>
        <Logo />
        <span className="hidden sm:block text-slate-300">
          / &nbsp; Operations
        </span>
        <button className="ml-auto" onClick={() => toggle(!demo)}>
          <Plus size={16} />
          Demo chat
        </button>
        <button
          className="!bg-transparent !px-1"
          aria-label="Sign out"
          onClick={exit}
        >
          <LogOut size={18} />
        </button>
      </header>
      <main className="max-w-[1560px] mx-auto p-4 md:px-8">
        {demo && (
          <Demo
            done={(id) => {
              limit({source:"demo",start:"",end:""});
              select(id);
              set({});
              find("");
              if(scope.source==="demo"&&!scope.start&&!scope.end) load();
              toggle(false);
            }}
          />
        )}
        <div className="flex items-center justify-between my-3">
          <h2 className="text-2xl font-bold">Recovery desk</h2>
          <span className="text-teal-700 text-xs">
            {error || "●  Live · every 4s"}
          </span>
        </div>
        <section aria-label="Report filters" className="flex flex-wrap items-center gap-3 mb-3 text-sm">
          <label>Report <select value={scope.source} onChange={e=>limit({...scope,source:e.target.value})}>
            <option value="">All sources</option><option value="auto">Operations</option>
            <option value="demo">Demo</option><option value="eval">Evaluation</option>
          </select></label>
          {["start","end"].map(k=><label key={k}>{k==="start"?"From":"To"} <input type="date" value={scope[k]} onChange={e=>limit({...scope,[k]:e.target.value})}/></label>)}
          <span className="text-xs text-slate-500">Case creation · IST · {d.cases.length} cases</span>
          {scope.start && scope.end && scope.end<scope.start && <span role="alert">End date precedes start date</span>}
        </section>
        <div className="metrics">
          {Object.entries(d.metrics).map(([k, v]) => (
            <div key={k} className={k.includes("cost")||k.includes("production")?"bg-teal-50":""}>
              <small>{k}</small>
              <b>{v}</b>
              {k==="Actual pilot cost" && <small>{d.costs?.pilot_source}</small>}
            </div>
          ))}
        </div>
        <Recovery data={d.costs}/>
        <Lab/>
        <details className="text-xs text-slate-600 my-3">
          <summary className="cursor-pointer">How metrics are counted</summary>
          SLA measures time from recorded delivery failure to first outbound chat, not customer receipt. Missing timestamps show Unknown. Across this report, contacted means an outgoing chat message, resolved
          means a successful action including returns, rescued means an accepted
          slot, address or payment change. Scheduled counts slots. Delivery data
          is unavailable. Median runs from chat creation to the latest
          successful resolution. Opt-outs count suppressed chats. Open errors
          include pending and rejected requests.
          {d.costs && <div className="mt-3 grid gap-2 leading-relaxed">
            <p><strong>Pilot spend</strong> covers all sources and dates for chat and AI. Each report models its own free allowance. {d.costs.pilot_source==="Free tier assumed" ?
              "Web chat is simulated and Gemini is assumed free. Billing is not connected." :
              "The operator supplied the cumulative amount."}</p>
            <p><strong>Estimated production cost</strong> uses the selected report, including unsuccessful outreach.
              {" "}Gemini 3.1 Flash-Lite {d.costs.llm} + WhatsApp India {d.costs.messages}, divided by {d.costs.rescues} accepted rescues. Totals use unrounded amounts.</p>
            <p>{d.costs.input_tokens.toLocaleString()} input and {d.costs.output_tokens.toLocaleString()} output tokens at ₹{d.costs.rates[0]} and ₹{d.costs.rates[1]} per million.
              {" "}{d.costs.billable} billable messages at ₹{d.costs.rates[2]} each. {d.costs.free} free replies under the monthly allowance.
              {" "}Assumes one number and full delivery. Excludes tax, hosting, staff and intermediary fees. A dash means missing data or no rescues.</p>
          </div>}
        </details>
        <div className="flex gap-2 flex-wrap mb-3">
          <label className="relative">
            <Search className="absolute left-3 top-3" size={15} />
            <input
              className="pl-9 w-44"
              placeholder="Search AWB"
              value={search}
              onChange={(e) => find(e.target.value)}
            />
          </label>
          {["state", "reason", "lang", "brand"].map((k) => (
            <select
              aria-label={k}
              key={k}
              value={filters[k] || ""}
              onChange={(e) => set({ ...filters, [k]: e.target.value })}
            >
              <option value="">
                All{" "}
                {
                  {
                    state: "statuses",
                    reason: "reasons",
                    lang: "languages",
                    brand: "brands",
                  }[k]
                }
              </option>
              {[...new Set(d.cases.map((c) => c[k]))].map((v) => (
                <option value={v} key={v}>
                  {label(v)}
                </option>
              ))}
            </select>
          ))}
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={!!filters.attention}
              onChange={(e) => set({ ...filters, attention: e.target.checked })}
            />
            Needs attention
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={prioritize} onChange={e=>sortQueue(e.target.checked)}/>
            Priority first
          </label>
          <button className="!text-teal-800 !bg-transparent text-xs" onClick={()=>{
            set({}); find(""); sortQueue(false); limit({source:"",start:"",end:""});
          }}>Clear filters</button>
        </div>
        <div className="board">
          <aside aria-label="Shipment queue">
            <div className="p-4 font-bold border-b bg-white sticky top-0 z-10">
              Cases · {list.length}
            </div>
            {list.map((c) => (
              <button
                key={c.id}
                className={"row " + (item === c ? "active" : "")}
                onClick={() => select(c.id)}
              >
                <div>
                  <b>{c.awb}</b>
                  <time>{time(c.created)}</time>
                </div>
                <div>
                  {c.brand} · {label(c.reason)} · {c.source}
                </div>
                {c.priority && <small className={c.priority.level==="High"?"text-red-700":c.priority.level==="Watch"?"text-amber-700":"text-slate-500"}>
                  {c.priority.level} · 30 min SLA {c.priority.sla}{c.priority.minutes!=null && " · "+c.priority.minutes+" min"}
                  {c.priority.reasons.length>0 && " · "+c.priority.reasons.join(", ")}
                </small>}
                <span className={c.attention ? "warn" : ""}>
                  {label(c.state)}
                  {c.attention_reason && <small>{c.attention_reason}</small>}
                </span>
              </button>
            ))}
          </aside>
          {item ? (
            <Detail key={item.id} item={item} reload={load} />
          ) : (
            <div className="m-auto text-center p-6">
              <PackageCheck className="mx-auto mb-3 text-teal-700" size={40} />
              {d.cases.length
                ? "No matching shipments"
                : "Create a demo chat or wait for the next sync."}
            </div>
          )}
        </div>
      </main>
    </>
  );
}
function App() {
  const [ok, enter] = state(false);
  return chatId ? (
    <Chat />
  ) : ok ? (
    <Desk
      exit={() => {
        password = "";
        enter(false);
      }}
    />
  ) : (
    <Login enter={enter} />
  );
}
createRoot(document.getElementById("root")).render(<App />);
