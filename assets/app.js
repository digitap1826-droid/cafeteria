const $ = (q) => document.querySelector(q),
  main = $("main"),
  modal = $("dialog"),
  staff = document.body.dataset.staff === "1",
  params = new URLSearchParams(location.search),
  endpoint = staff ? "/staff/" : "/api/" + location.search;
let D,
  C,
  page = staff ? "Dashboard" : "Menu",
  cart,
  category = "",
  diet = "",
  search = "",
  method = "",
  busy = false,
  seq = 0,
  last = "",
  timer,
  filters = {},
  audio;
const e = (x) =>
    String(x ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    ),
  money = (n) => "₹" + (n / 100).toFixed(2).replace(/\.00$/, ""),
  sum = (rows, k = "total") => rows.reduce((n, x) => n + x[k], 0),
  date = (t) =>
    new Date(t).toLocaleDateString("sv-SE", { timeZone: "Asia/Kolkata" }),
  time = (t) =>
    new Date(t).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }),
  today = () => date(Date.now()),
  dead = (o) => ["Cancelled", "Rejected"].includes(o.status);
const paths = {
  user: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a8 6 0 0 1 16 0v2",
  phone: "M7 3H4Q1 4 4 11Q8 19 17 21Q21 22 21 17L16 14L13 16Q9 14 8 11L10 8Z",
  table: "M2 6H22V10H2ZM6 10L4 21M18 10L20 21M6 16H18",
  guests:
    "M12 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M1 21a7 6 0 0 1 14 0M16 4q7 4 0 8M18 15q5 1 5 6",
  arrow: "M3 12H21M14 5L21 12L14 19",
  lock: "M5 10H19V21H5ZM8 10V7a4 4 0 0 1 8 0v3M12 15V17",
  cup: "M3 10H18V14Q18 20 11 20H10Q3 20 3 14ZM18 11Q26 11 18 16M2 23H20M7 7C10 4 5 4 8 1M12 7C15 4 10 4 13 1",
};
const icon = (k) =>
    `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`,
  btn = (label, action, value = "", cls = "") =>
    `<button type="button" class="${cls}" data-a="${action}" data-v="${e(value)}">${label}</button>`,
  nav = (p) => btn(p, "page", p, page === p ? "" : "light"),
  opts = (arr, v) =>
    arr
      .map((x) => `<option ${x == v ? "selected" : ""}>${e(x)}</option>`)
      .join(""),
  logo = () => (C.logo ? `<img class="logo" src="${e(C.logo)}">` : icon("cup"));
function toast(s) {
  $("#toast").textContent = s;
  clearTimeout(timer);
  timer = setTimeout(() => ($("#toast").textContent = ""), 4300);
}
function save() {
  localStorage.setItem("cart" + D.visit, JSON.stringify(cart));
}
async function sync(post) {
  if (busy) return false;
  if (post) busy = true;
  let n = ++seq;
  try {
    let res = await fetch(
        endpoint,
        post
          ? {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": document.cookie.match(/csrftoken=([^;]+)/)?.[1],
              },
              body: JSON.stringify(post),
            }
          : {},
      ),
      str = await res.text();
    if (n !== seq) return;
    if (res.status === 403) {
      if (staff) location.assign("/manage/login/?next=/admin/");
      else toast("Refresh to resume your session");
      return;
    }
    let d = JSON.parse(str);
    if (d.error) {
      toast(d.error);
      return false;
    }
    if (!post && last === str && page !== "Kitchen") return;
    if (
      !post &&
      D &&
      staff &&
      document.activeElement.dataset.filter !== undefined
    )
      return;
    if (
      (D && staff && d.orders[0]?.id > D.orders[0]?.id) ||
      (D && staff && !D.orders.length && d.orders.length)
    ) {
      toast("New order received");
      if (audio && d.c.sound) {
        let osc = audio.createOscillator();
        osc.connect(audio.destination);
        osc.start();
        osc.stop(audio.currentTime + 0.2);
      }
    }
    if (d.visit !== D?.visit) {
      cart = JSON.parse(localStorage.getItem("cart" + d.visit) || "null") || {
        lines: [],
        note: "",
      };
      page = "Menu";
    }
    if (!staff && !d.visit && D?.visit) {
      page = "Menu";
      modal.close();
    }
    if (d.role === "Kitchen") page = "Kitchen";
    if (d.role === "Cashier" && page === "Dashboard") page = "Live Orders";
    if (cart && d.items) {
      for (let line of cart.lines) {
        let item = d.items.find((i) => i.id === line.id);
        if (item && item.price !== line.price) {
          line.price = item.price;
          toast("Prices updated. Please review your cart.");
        }
      }
    }
    D = d;
    C = d.c;
    last = str;
    if (
      post?.op === "order" ||
      (cart?.token && d.orders?.some((o) => o.token === cart.token))
    ) {
      cart = { lines: [], note: "" };
      save();
      page = "Orders";
    }
    if (post?.op === "join") history.replaceState({}, "", "/");
    render();
    return true;
  } catch (err) {
    console.error(err);
    toast("Connection interrupted. Retrying…");
  } finally {
    if (post) busy = false;
  }
}
function welcome() {
  let field = (label, k, html) =>
    `<label>${label}<span class="field">${icon(k)}${html}</span></label>`;
  return `<section class="welcome"><div class="picture"><div class="brand">${logo()} <span>${e(C.name)}</span></div><div class="caption"><small>${e(C.welcome)}</small><h1>${e(C.name)}</h1></div></div>
 <div class="entry"><form id="join"><div class="eyebrow">Dine in</div><h2>Take a seat</h2><p>Enter your details to start ordering at your table.</p>
 ${field("Your name", "user", '<input name="name" autocomplete="given-name" placeholder="Enter your name" maxlength="60" required>')}
 ${field("Mobile number", "phone", '<b>+91</b><input type="tel" inputmode="numeric" autocomplete="tel-national" name="mobile" pattern="[6-9][0-9]{9}" maxlength="10" title="Enter a 10-digit Indian mobile number" placeholder="Enter mobile number" required>')}
 <div class="pair">${field("Table number", "table", `<select required name="table" ${D.selected ? "disabled" : ""}><option value="">Select table</option>${opts(D.tables, D.selected)}</select>`)}
 ${field(
   "Guests <em>(optional)</em>",
   "guests",
   `<select name="guests"><option value="">Guests</option>${opts(
     Array.from({ length: 30 }, (_, i) => i + 1),
     1,
   )}</select>`,
 )}</div>
 <button class="start" ${C.closed || !D.tables.length || (C.require_qr && !D.selected) || (params.has("table") && !D.selected) ? "disabled" : ""}>${C.closed ? "Café closed" : !D.tables.length ? "No tables configured" : (C.require_qr || params.has("table")) && !D.selected ? "Scan your table QR" : "Start Ordering"} ${icon("arrow")}</button>
 <footer>${icon("lock")} Your details are used for table service</footer><footer>${e([C.hours, C.contact, C.address].filter(Boolean).join(" · "))}</footer></form></div></section>`;
}
const amount = () =>
    cart.lines.reduce((s, l) => s + l.price * l.count * 100, 0),
  total = () =>
    Math.round((amount() * (100 - C.discount) * (100 + C.gst)) / 10000),
  step = (i) =>
    `<div class="row">${btn("−", "minus", i, "light")} ${cart.lines[i].count} ${btn("+", "plus", i)}</div>`;
function menu() {
  return `<h2>Our menu</h2><p>${e(C.offer)} ${C.discount ? C.discount + "% off" : ""}</p><div class="row"><input id="search" type="search" placeholder="Search the menu" value="${e(search)}"><select id="diet">${opts(["All food", "Vegetarian", "Non-vegetarian"], diet)}</select></div>
 <div class="tabs">${["", ...new Set(D.items.map((i) => i.category))].map((x) => btn(e(x || "All"), "category", x, x === category ? "" : "light")).join("")}</div><div class="grid">${
   D.items
     .filter(
       (i) =>
         (!category || category === i.category) &&
         (!diet || diet === "All food" || i.veg === (diet === "Vegetarian")) &&
         i.name.toLowerCase().includes(search.toLowerCase()),
     )
     .map((i) => {
       let idx = cart.lines.findIndex((l) => l.id === i.id);
       return `<article>${i.photo ? `<img loading="lazy" src="${e(i.photo)}" alt="">` : ""}<small class="${i.veg ? "" : "red"}">${i.veg ? "Veg" : "Non-veg"} · ${i.stock} ${i.best ? "· Bestseller" : ""} ${i.chef ? "· Chef’s pick" : ""}</small><h3>${e(i.name)}</h3>${e(i.portion)} ${e(i.description)} ${i.allergens ? "Allergens · " + e(i.allergens) : ""}
 ${i.options ? `<select id="opt${i.id}"><option value="">Standard</option>${opts(i.options.split(",").map((x) => x.trim()))}</select>` : ""}
 <div class="spread"><strong>₹${i.price}</strong>${i.stock === "Out of stock" ? "Unavailable" : idx >= 0 && !i.options ? step(idx) : btn("Add +", "add", i.id)}</div></article>`;
     })
     .join("") || "No matching items"
 }</div><p>Images are illustrative. Please check allergies with staff before ordering.</p>${cart.lines.length ? btn("View cart · " + sum(cart.lines, "count") + " items · " + money(total()), "page", "Cart", "sticky") : ""}`;
}
function bill(o) {
  return `<p>Subtotal ${money(o.subtotal)} · Discount ${o.discount}% (−${money((o.subtotal * o.discount) / 100)}) · GST ${o.gst}% (${money(o.total - (o.subtotal * (100 - o.discount)) / 100)})</p><strong>Total ${money(o.total)}</strong>`;
}
function basket() {
  if (!cart.lines.length)
    return `<h2>${icon("cup")} Your cart is empty</h2>${nav("Menu")}`;
  if (!method || !(method === "UPI" ? C.upi : C.cash))
    method = C.cash ? "Cash" : C.upi ? "UPI" : "";
  return `<h2>Your cart</h2><article>${cart.lines.map((l, i) => `<div class="spread"><b>${e(l.name)} ${e(l.option)} · ₹${l.price}</b>${step(i)}${btn("Remove", "remove", i, "light")}</div>`).join("")}<textarea id="note" maxlength="240" placeholder="Special cooking instructions">${e(cart.note)}</textarea>${bill({ ...C, total: total(), subtotal: amount() })}<h3>Payment method</h3>${[
    C.cash && "Cash",
    C.upi && "UPI",
  ]
    .filter(Boolean)
    .map((x) => btn(x, "method", x, x === method ? "" : "light"))
    .join(
      " ",
    )}<hr>${method && !C.paused && !C.closed ? btn("Place order · " + money(total()), "order") : "Ordering paused"} ${nav("Menu")}</article>`;
}

const stages = ["Placed", "Accepted", "Preparing", "Ready", "Served"],
  boss = () => ["Owner", "Manager"].includes(D.role);
function details(o, k = false) {
  return `<small>Table ${o.table} · #${o.id} · ${time(o.time)}</small><h3>${k ? "Kitchen ticket" : e(o.name) + " " + e(o.mobile)}</h3>${o.lines.map((l) => `<div class="spread">${l.count} × ${e(l.name)} ${e(l.option)} <b>${k ? "" : money(l.price * 100 * l.count)}</b></div>`).join("")}<strong>${e(o.note)}</strong>${k ? "" : bill(o) + `<p>${o.method} · ${o.pay} ${e(o.ref)} ${o.paid ? time(o.paid) : ""} ${o.refund ? "Refund " + time(o.refund) : ""}</p>`}`;
}
function orderCard(o) {
  let k = page === "Kitchen",
    min = Math.floor((Date.now() - Date.parse(o.time)) / 60000),
    next = stages[stages.indexOf(o.status) + 1],
    act = (x, l) => btn(l || x, x, o.id);
  return `<article>${details(o, k)}<h3>${o.status} · ${k ? min + " min elapsed " + (min > o.minutes ? "· Delayed" : "") : "Est. " + o.minutes + " min"}</h3>
 ${
   staff
     ? `<div class="row">${next && !dead(o) && (boss() || (k ? ["Preparing", "Ready"] : ["Accepted", "Served"]).includes(next)) ? act(next, { Accepted: "Accept", Preparing: "Start preparing", Ready: "Mark ready", Served: "Mark served" }[next]) : ""}
 ${!k && !dead(o) && o.status !== "Served" ? act("Cancelled", "Cancel") + (o.status === "Placed" ? act("Rejected", "Reject") : "") : ""}
 ${k ? "" : (o.pay === "Pending" ? act("Paid", o.method === "Cash" ? "Confirm cash" : "Verify UPI") + act("Failed", "Mark failed") : o.pay === "Failed" ? act("Retry") : o.pay === "Paid" && boss() ? act("Refunded", "Record refund") : "") + act("print", "Print bill")}
 ${act("ticket", "Print ticket")}</div>`
     : `${dead(o) ? "" : stages.map((s) => `<span class="${s === o.status ? "current" : ""}">${s}</span>`).join(" → ")}
 ${o.uri ? `<p>Pay ${money(o.total)} once. Staff will verify your transfer.</p><img class="qr" src="/qr/pay/${o.id}/" alt="UPI QR"><a class="button" href="${e(o.uri)}">Open UPI App</a> ${act("reference", "Enter reference")}` : ""}
 ${o.pay === "Paid" ? act("receipt", "Download receipt") : o.pay === "Failed" ? "Please contact staff before retrying." : ""}`
 }</article>`;
}
function requests() {
  return D.requests
    .map(
      (x) =>
        `<p>Table ${x.table} · ${x.kind} · ${x.state} ${staff ? btn(x.state === "New" ? "Acknowledge" : "Complete", "service", x.id) : ""}</p>`,
    )
    .join("");
}
function tracking() {
  return `<h2>Session bill · ${money(sum(D.orders.filter((o) => !dead(o) && o.pay !== "Refunded")))}</h2>${nav("Menu")} ${D.orders.some((o) => o.status === "Served") && !D.rated ? btn("Rate service", "feedback") : ""}<p>${e(C.thanks)}</p>${D.orders.map(orderCard).join("") || "No orders yet"}`;
}
function floor() {
  return `<div class="grid">${
    D.tables
      .map((t) => {
        let os = D.orders.filter((o) => t.visits.includes(o.visit)),
          rs = D.requests.filter((x) => x.table === t.number),
          status = !t.visits.length
            ? "Available"
            : rs.some((x) => x.kind === "Bill")
              ? "Bill requested"
              : os.find((o) => !dead(o))?.status || "Occupied";
        return `<article><small>${t.seats} seats · ${status}</small><h3>Table ${t.number} · ${money(sum(os.filter((o) => !dead(o) && o.pay !== "Refunded")))}</h3>${rs.map((x) => x.kind).join(", ")}<p>${os.map((o) => "#" + o.id + " " + o.status).join(", ")}</p>${boss() ? btn("Table QR", "qr", t.id) : ""} ${t.visits.length ? btn("Combined bill", "combined", t.id) + btn("Close table", "close", t.id) : ""}</article>`;
      })
      .join("") || "Add tables in Table Management."
  }</div>`;
}
let start = today(),
  end = today(),
  report = [];
function analytics() {
  let inside = (t) => t && date(t) >= start && date(t) <= end,
    os = D.orders.filter((o) => inside(o.time)),
    sales = D.orders.filter((o) => inside(o.paid) || inside(o.refund)),
    active = D.orders.filter((o) => !dead(o) && o.status !== "Served"),
    paid = sales.filter((o) => inside(o.paid));
  report = sales.map((o) => ({
    ...o,
    net: o.total * (Number(!!inside(o.paid)) - Number(!!inside(o.refund))),
  }));
  let rev = sum(report, "net"),
    cash = sum(
      report.filter((o) => o.method === "Cash"),
      "net",
    ),
    stats = {
      "Net revenue": money(rev),
      Orders: os.length,
      "Active now": active.length,
      Pending: active.filter((o) => o.status === "Placed").length,
      Served: os.filter((o) => o.status === "Served").length,
      Cancelled: os.filter(dead).length,
      "Verified UPI": paid.filter((o) => o.method === "UPI").length,
      "Cash payments": paid.filter((o) => o.method === "Cash").length,
      "Payments pending": D.orders.filter((o) => o.pay === "Pending").length,
      "Tables in use": D.tables.filter((t) => t.visits.length).length,
      "Avg. paid order": money(sum(paid) / (paid.length || 1)),
      "Low stock": D.stock.filter((s) => s === "Low stock").length,
      "Out of stock": D.stock.filter((s) => s === "Out of stock").length,
      "Avg. rating": D.feedback.length
        ? (sum(D.feedback, "stars") / D.feedback.length).toFixed(1)
        : "—",
    };
  let daily = {},
    items = {},
    cats = {},
    tables = {},
    hours = {};
  function add(obj, key, val) {
    obj[key] = (Object.hasOwn(obj, key) ? obj[key] : 0) + val;
  }
  for (let o of report) {
    if (inside(o.paid)) add(daily, date(o.paid), o.total);
    if (inside(o.refund)) add(daily, date(o.refund), -o.total);
    add(tables, "Table " + o.table, o.net);
    for (let l of o.lines) {
      add(items, l.name, (l.count * o.net) / o.total);
      add(
        cats,
        l.category,
        Math.round((o.net * l.price * 100 * l.count) / o.subtotal),
      );
    }
  }
  for (let o of os)
    add(
      hours,
      time(o.time).split(", ")[1]?.split(":")[0] + " " + time(o.time).slice(-2),
      1,
    );
  function bars(data, unit = false) {
    let max = Math.max(1, ...Object.values(data).map(Math.abs));
    return (
      Object.entries(data)
        .sort((a, b) => b[1] - a[1])
        .map(
          ([k, v]) =>
            `<div title="${e(k)}"><div class="spread">${e(k)} <b>${unit ? money(v) : v}</b></div><meter min="0" max="${max}" value="${Math.abs(v)}"></meter></div>`,
        )
        .join("") || "No data yet"
    );
  }
  let days = Object.keys(daily).sort(),
    max = Math.max(1, ...Object.values(daily).map(Math.abs)),
    points = days.map((d, i) => [
      5 + (290 * i) / Math.max(1, days.length - 1),
      55 - (50 * daily[d]) / max,
    ]);
  let ratio =
    (100 * Math.max(0, cash)) /
    Math.max(1, Math.max(0, cash) + Math.max(0, rev - cash));
  return `<div class="row">${["Day", "Week", "Month", "Year"].map((x, i) => btn(x, "range", i, "light")).join("")}<input type="date" id="from" value="${start}"> to <input type="date" id="to" value="${end}">${btn("CSV", "csv")} ${btn("Print", "report")}</div><div class="stats">${Object.entries(
    stats,
  )
    .map(([k, v]) => `<article>${k}<h3>${v}</h3></article>`)
    .join("")}</div>
 <div class="grid"><article><h3>Daily net sales</h3><svg class="plot" viewBox="0 0 300 110"><polyline points="${points.join(" ")}"/>${points.map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="3"><title>${days[i]} · ${money(daily[days[i]])}</title></circle>`).join("")}</svg>${bars(daily, true)}</article>
 <article><h3>Payment mix</h3>${rev > 0 && cash >= 0 && rev >= cash ? `<div class="pie" title="Cash ${ratio.toFixed(1)}%" style="background:conic-gradient(#626b45 ${ratio}%,#35271f 0)"></div>` : ""}Cash · ${money(cash)}<p>UPI · ${money(rev - cash)}</p></article>
 <article><h3>Items · net units</h3>${bars(items)}</article><article><h3>Category sales</h3>${bars(cats, true)}</article><article><h3>Tables</h3>${bars(tables, true)}</article><article><h3>Order hours</h3>${bars(hours)}</article></div>`;
}
function dashboard() {
  let links = {
    "Menu Management": "shop/item/",
    Categories: "shop/category/",
    "Stock Management": "shop/item/",
    "Stock & audit history": "shop/event/",
    "Table Management": "shop/table/",
  };
  if (D.role === "Owner")
    Object.assign(links, {
      "Staff Management": "auth/user/",
      Settings: "shop/cafe/1/change/",
    });
  let tabs =
    D.role === "Kitchen"
      ? ["Kitchen"]
      : [
          ...(boss()
            ? ["Dashboard", "Sales Analytics", "Customer Feedback", "Kitchen"]
            : []),
          "Live Orders",
          "Payments",
          "Floor",
          "Notifications",
        ];
  let list = D.orders.filter((o) =>
    Object.entries(filters).every(
      ([k, v]) =>
        !v ||
        (k === "time"
          ? date(o.time) === v
          : k === "q"
            ? [o.id, o.name, o.mobile]
                .join(" ")
                .toLowerCase()
                .includes(v.toLowerCase())
            : o[k] == v),
    ),
  );
  let feed = () =>
    D.events.map((x) => `<p>${time(x.created)} · ${e(x.message)}</p>`).join("");
  return `<aside>${logo()}<h3>${e(C.name)}</h3><small>${D.role}</small>${tabs.map(nav).join("")}${
    boss()
      ? Object.entries(links)
          .map(([l, p]) => `<a href="/manage/${p}">${l}</a>`)
          .join("")
      : ""
  }${btn(audio ? "Sound on" : "Enable sound", "sound")}<form method="post" action="/manage/logout/"><input type="hidden" name="csrfmiddlewaretoken" value="${e(document.cookie.match(/csrftoken=([^;]+)/)?.[1])}"><button>Logout</button></form></aside>
 <section class="desk"><h2>${page} · ${D.orders.filter((o) => o.status === "Placed").length} new</h2>${D.role === "Kitchen" ? "" : requests()}
 ${
   page === "Floor"
     ? floor()
     : page === "Notifications"
       ? feed() || "No alerts"
       : page === "Customer Feedback"
         ? D.feedback
             .map(
               (f) =>
                 `<article>${time(f.created)} · ${f.stars}/5 · ${e(f.comment)}</article>`,
             )
             .join("") || "No ratings yet"
         : page === "Dashboard" || page === "Sales Analytics"
           ? analytics() +
             (page === "Dashboard"
               ? "<h3>Recent orders</h3>" +
                 D.orders.slice(0, 4).map(orderCard).join("") +
                 feed()
               : "")
           : `<div class="row"><input data-filter="q" placeholder="Search orders" value="${e(filters.q)}"><input data-filter="time" type="date" value="${e(filters.time)}"><input data-filter="table" placeholder="Table" value="${e(filters.table)}">${Object.entries(
               {
                 status: [...stages, "Cancelled", "Rejected"],
                 ...(D.role === "Kitchen"
                   ? {}
                   : {
                       method: ["UPI", "Cash"],
                       pay: [
                         "Pending",
                         "Paid",
                         "Failed",
                         "Refunded",
                         "Cancelled",
                       ],
                     }),
               },
             )
               .map(
                 ([k, arr]) =>
                   `<select data-filter="${k}"><option value="">All ${k}</option>${opts(arr, filters[k])}</select>`,
               )
               .join(
                 "",
               )}</div><div class="grid">${list.map(orderCard).join("") || "No orders"}</div>`
 }</section>`;
}
function render() {
  let focus = document.activeElement,
    id = focus.id,
    pos = focus.selectionStart,
    scroll = $(".tabs")?.scrollLeft;
  main.innerHTML = staff
    ? dashboard()
    : !D.visit
      ? welcome()
      : `<header><b>${logo()} ${e(C.name)} · Table ${D.table}</b><div class="row">${["Menu", "Cart", "Orders"].map(nav).join("")}${btn("Service", "help")}</div></header><section class="wrap">${page === "Menu" ? menu() : page === "Cart" ? basket() : tracking()}</section>`;
  if (id && document.getElementById(id)) {
    let el = document.getElementById(id);
    el.focus();
    if (pos != null) el.setSelectionRange(pos, pos);
  }
  if (scroll && $(".tabs")) $(".tabs").scrollLeft = scroll;
}

function show(html) {
  modal.innerHTML = `<button class="close light" data-a="dismiss">Close</button><h3>${e(C.name)}</h3>${html}`;
  modal.showModal();
}
function download(name, body) {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([body], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
document.addEventListener("submit", (ev) => {
  if (ev.target.id !== "join") return;
  ev.preventDefault();
  let data = Object.fromEntries(new FormData(ev.target));
  sync({
    ...data,
    table: D.selected || data.table,
    code: params.get("table"),
    op: "join",
  });
});
document.oninput = (ev) => {
  let x = ev.target;
  if (x.id === "search") {
    search = x.value;
    render();
  }
  if (x.id === "note") {
    cart.note = x.value;
    save();
  }
};
document.onchange = (ev) => {
  let x = ev.target;
  if (x.dataset.filter) filters[x.dataset.filter] = x.value;
  else if (x.id === "diet") diet = x.value;
  else if (x.id === "from") start = x.value;
  else if (x.id === "to") end = x.value;
  else return;
  render();
};
document.onclick = async (ev) => {
  let b = ev.target.closest("[data-a]");
  if (!b || busy) return;
  let { a, v } = b.dataset,
    id = Number(v),
    o = D.orders?.find((o) => o.id === id);
  if (a === "dismiss") return modal.close();
  if (a === "page") {
    page = v;
    filters = {};
    window.scrollTo(0, 0);
  } else if (a === "category") category = v;
  else if (a === "method") method = v;
  else if (a === "add") {
    let i = D.items.find((i) => i.id === id),
      option = $("#opt" + id)?.value || "",
      l = cart.lines.find((l) => l.id === id && l.option === option);
    if (l) l.count = Math.min(30, l.count + 1);
    else
      cart.lines.push({ id, option, name: i.name, price: i.price, count: 1 });
    save();
  } else if (["minus", "plus", "remove"].includes(a)) {
    let l = cart.lines[id];
    l.count = Math.min(30, l.count + (a === "plus" ? 1 : -1));
    if (!l.count || a === "remove") cart.lines.splice(id, 1);
    save();
  } else if (a === "order") {
    cart.token ??= crypto.randomUUID();
    save();
    return sync({ ...cart, method, total: total(), op: a });
  } else if (a === "help")
    return show(
      requests() +
        ["Water", "Waiter", "Bill"]
          .map((k) => btn("Request " + k, "request", k))
          .join(" "),
    );
  else if (a === "request") {
    modal.close();
    if (await sync({ op: a, kind: v })) toast("Request sent");
    return;
  } else if (a === "feedback")
    return show(
      `<select id="stars">${opts([5, 4, 3, 2, 1])}</select> stars<textarea id="comment" maxlength="240" placeholder="How was your visit?"></textarea>${btn("Submit", "rate")}`,
    );
  else if (a === "rate") {
    let payload = {
      op: "feedback",
      stars: $("#stars").value,
      comment: $("#comment").value,
    };
    modal.close();
    await sync(payload);
    return;
  } else if (a === "reference") {
    let ref = prompt("Bank transaction reference");
    if (ref) await sync({ op: a, id, ref });
    return;
  } else if (a === "sound") {
    if (audio) {
      audio.close();
      audio = null;
    } else audio = new AudioContext();
  } else if (a === "range") {
    let d = new Date(today());
    if (id === 1) d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
    if (id === 2) d.setUTCDate(1);
    if (id === 3) d.setUTCMonth(0, 1);
    start = date(d);
    end = today();
  } else if (a === "csv")
    return download(
      "sales.csv",
      "Order,Table,Method,Paid,Refund,Net INR\n" +
        report
          .map((o) =>
            [o.id, o.table, o.method, o.paid, o.refund, o.net / 100].join(","),
          )
          .join("\n"),
    );
  else if (a === "report" || a === "paper") return print();
  else if (a === "receipt") {
    let el = document.createElement("div");
    el.innerHTML = details(o).replace(/<\/(div|h3|p|small)>/g, "\n");
    return download(
      "receipt-" + id + ".txt",
      [C.name, C.address, C.contact, el.textContent].join("\n"),
    );
  } else if (["ticket", "print", "combined", "qr"].includes(a)) {
    let rows =
      a === "combined"
        ? D.orders.filter(
            (x) =>
              D.tables.find((t) => t.id === id).visits.includes(x.visit) &&
              !dead(x),
          )
        : [o];
    return show(
      (a === "qr"
        ? `<img class="qr" src="/qr/table/${id}/"><a download="table.png" href="/qr/table/${id}/">Download</a>`
        : rows.map((x) => details(x, a === "ticket")).join("<hr>") +
          (a === "combined"
            ? "Combined · " +
              money(sum(rows.filter((x) => x.pay !== "Refunded")))
            : "")) + btn("Print", "paper"),
    );
  } else {
    let ref = "";
    if (a === "Paid" && o.method === "UPI") {
      ref = prompt("Check the bank credit and enter its unique reference");
      if (!ref) return;
    }
    if (
      ["Paid", "Rejected", "Cancelled", "Refunded", "close", "Failed"].includes(
        a,
      ) &&
      !confirm(
        a === "Paid"
          ? "Confirm funds received for " + money(o.total) + "?"
          : a === "Refunded"
            ? "Already refunded in full outside the site?"
            : "Confirm " + b.textContent + "?",
      )
    )
      return;
    return sync({ op: a, id, ref });
  }
  render();
};
sync();
setInterval(() => {
  if (!document.hidden && !modal.open) sync();
}, 3000);
