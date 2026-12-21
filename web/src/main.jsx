import React, { useState as state, useEffect as effect, useRef } from "react";
import {
  PackageCheck,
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
const langs = { en: "English", hi: "हिन्दी", hinglish: "Hinglish", ta: "தமிழ்" };
const label = (x) => reasons[x] || langs[x] || x.replaceAll("_", " ");
const time = (x) =>
  new Date(x * 1000).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  });
const chatId = location.hash.slice(1);
const operator = new URLSearchParams(location.search).has("ops");
function demoSession() {
  const id = sessionStorage.getItem("demo") || Array.from(crypto.getRandomValues(new Uint8Array(32)), b => b.toString(16).padStart(2,"0")).join("");
  sessionStorage.setItem("demo", id);
  return "Demo " + id;
}
let password = "";
async function api(path, data) {
  const r = await fetch("/api/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: operator ? "Bearer " + password : demoSession(),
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
    load();
    let id = setInterval(() => { if (!document.hidden) load(); }, 4000);
    return () => clearInterval(id);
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
          if (operator) password = e.target.password.value;
          try {
            await api("ops");
            enter(true);
          } catch (err) {
            fail(err.message);
          }
        }}
      >
        <Headset size={34} color="#147365" />
        <h2 className="text-3xl font-bold mt-6">{operator ? "Desk sign in" : "Explore the recovery desk"}</h2>
        <p className="mb-8 mt-2 text-slate-500">
          {operator ? "Review failed attempts and help customers." : "Create a sample shipment and try a customer conversation. Use fictional details only."}
        </p>
        {operator && <label>
          Operations password
          <input
            className="w-full mt-2 mb-4"
            name="password"
            type="password"
            required
            autoComplete="current-password"
          />
        </label>}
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
    <section className="detail">
      <div className="flex flex-wrap items-center justify-between p-4 gap-2 border-b">
        <div>
          <b>{item.awb}</b>
          <p className="text-xs text-slate-500">
            {item.brand} · {label(item.lang)}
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
        <span className="ml-auto text-xs">IST</span>
      </div>
      {error}
      {timeline ? (
        <div className="overflow-auto px-5">
          {d.events.map((x, i) => (
            <div key={i} className="border-t py-3 break-words">
              <time>{time(x.at)}</time>
              <b>{x.kind}</b> &nbsp;{String(x.value)}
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
      {Object.entries({ reason: reasons, language: langs }).map(([k, obj]) => (
        <select name={k} key={k} aria-label={k}>
          {Object.entries(obj).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      ))}
      <button disabled={busy}>
        {busy ? "Creating…" : "Create sandbox NDR"}
      </button>
      <p role="alert">{error}</p>
    </form>
  );
}
function Desk({ exit }) {
  const [d, load, error] = useLive("ops"),
    [filters, set] = state({}),
    [id, select] = state(""),
    [demo, toggle] = state(!operator),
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
  const item = list.find((c) => c.id === id) || list[0];
  return (
    <>
      <header>
        <Logo />
        <span className="hidden sm:block text-slate-300">
          / &nbsp; {operator ? "Operations" : "Demo workspace"}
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
              select(id);
              set({});
              find("");
              load();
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
        <div className="metrics">
          {Object.entries(d.metrics).map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <details className="text-xs text-slate-600 my-3">
          <summary className="cursor-pointer">How metrics are counted</summary>
          Across all cases, contacted means an outgoing chat message, resolved
          means a successful action including returns, rescued means an accepted
          slot, address or payment change. Scheduled counts slots. Delivery data
          is unavailable. Median runs from chat creation to the latest
          successful resolution. Opt-outs count suppressed chats. Failed writes
          include pending and rejected requests. Per rescue includes configured
          outbound message and model costs. A dash means missing data.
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
        </div>
        <div className="board">
          <aside>
            <div className="p-4 font-bold border-b">
              Shipments · {list.length}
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
                  {c.brand} · {label(c.reason)}
                </div>
                <span className={c.attention ? "warn" : ""}>
                  {label(c.state)}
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
        sessionStorage.removeItem("demo");
        enter(false);
      }}
    />
  ) : (
    <Login enter={enter} />
  );
}
createRoot(document.getElementById("root")).render(<App />);
