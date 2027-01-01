// Port of simulate() in night.py, over per-city totals in data.js
function simulate(cities, waiver, plan, kept, cost, refunds) {
  return Object.entries(cities).map(([city, c]) => {
    const gs = [c.control, c.free_delivery], sum = f => gs.reduce((a, g) => a + f(g), 0);
    const value = g => g.margin - (refunds ? g.refund : 0);
    let margin = sum(value), orders = sum(g => g.orders);
    if (waiver !== "half") {
      const g = waiver === "none" ? c.control : c.free_delivery, scale = sum(x => x.people) / g.people;
      margin = value(g) * scale; orders = g.orders * scale;
    }
    const n = c.stores, k = plan ? plan[city] : n, served = k ? k / n + (1 - k / n) * kept : 0;
    return { city, orders: orders * served, profit: margin * served - k * cost * 56 };
  });
}
function run() {
  const $ = id => document.getElementById(id), form = $("sim"), stores = [...form.querySelectorAll("[data-city]")];
  const sign = x => x < 0 ? "−" : "+", lakh = x => `${sign(x)}₹${(Math.abs(x) / 1e5).toFixed(2)} lakh`;
  function update() {
    form.querySelectorAll("input[type=range]").forEach(i => i.parentElement.querySelector("output").textContent = i.id === "kept" ? i.value + "%" : i.value);
    const out = simulate(DATA.cities, form.elements.w.value, Object.fromEntries(stores.map(i => [i.dataset.city, +i.value])), $("kept").value / 100, +$("cost").value, $("ref").checked);
    const total = out.reduce((a, r) => a + r.profit, 0), orders = out.reduce((a, r) => a + r.orders, 0);
    $("total").textContent = lakh(total);
    $("per").textContent = orders ? `${total < 0 ? "−" : ""}₹${Math.abs(total / orders).toFixed(2)}` : "–";
    $("ord").textContent = Math.round(orders).toLocaleString("en-IN");
    const loss = Math.max(0, ...out.map(r => -r.profit)), gain = Math.max(0, ...out.map(r => r.profit)), span = 100 / (loss + gain || 1);
    $("bars").innerHTML = out.map(r => `<div class="bar"><p><span>${r.city}</span><b>${lakh(r.profit)}</b></p><div><i style="left:${(loss + Math.min(0, r.profit)) * span}%;width:${Math.abs(r.profit) * span}%;background:${r.profit < 0 ? "#d8372a" : "#3a47a8"}"></i><em style="left:${loss * span}%"></em></div></div>`).join("");
  }
  function preset(w, plan) { form.elements.w.value = w; stores.forEach(i => i.value = plan[i.dataset.city]); $("cost").value = 2300; update(); }
  const all = Object.fromEntries(Object.entries(DATA.cities).map(([c, v]) => [c, v.stores]));
  $("today").onclick = () => preset("half", all);
  $("rec").onclick = () => { $("kept").value = 0; preset("none", { Bengaluru: 4, Mumbai: 4, Gurugram: 0, Hyderabad: 0 }); };
  form.oninput = update;
  preset("half", Object.fromEntries(Object.entries(DATA.cities).map(([c, v]) => [c, v.stores])));
}
