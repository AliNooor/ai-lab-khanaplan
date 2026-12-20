// Every screen as a function that returns HTML. No network and no events here.
import { DEFAULT_PROFILE, state } from './store.js';

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = (text) => String(text ?? '').replace(/[&<>"']/g, (c) => ESCAPES[c]);
export const rs = (n) => `Rs ${Math.round(n).toLocaleString('en-PK')}`;
const DAY_NAMES = { Mon: 'Monday', Tue: 'Tuesday', Wed: 'Wednesday', Thu: 'Thursday', Fri: 'Friday', Sat: 'Saturday', Sun: 'Sunday' };
const SWAP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 0 1 15-6.7L21 8M21 3v5h-5M21 12a9 9 0 0 1-15 6.7L3 16M3 21v-5h5"/></svg>';

export const fullName = (meal) => meal.name + (meal.side ? ` + ${meal.side}` : '') + (meal.roti ? ` + ${meal.roti} roti` : '');

export function planView(changed = []) {
  if (!state.profile) {
    return `<h1>Plan 7 days of home food, <span>inside your budget</span></h1>
      <section class="card empty"><h2>Start with your family</h2>
      <p class="muted">Tell us your budget, family size and goal. You get 21 meals and a shopping list.</p>
      <a class="btn" href="#profile">Fill in my profile</a></section>`;
  }
  const result = state.result;
  if (!result) {
    return `<h1>Your week, <span>ready to plan</span></h1>
      <section class="card empty"><p class="muted">Your profile is saved.</p>
      <button class="btn" data-do="plan">Make my plan</button></section>`;
  }
  if (!result.ok) return whyView(result);

  const used = Math.min(100, (result.cost_family / result.budget_family) * 100);
  const left = result.budget_family - result.cost_family;
  const people = state.profile.family_size;
  return `<div class="head"><h1>Your week, <span>inside the budget</span></h1>
      <a class="btn light" href="#profile">Change budget or goal</a></div>
    <section class="card blue budget">
      <div><p>Groceries for ${people} ${people === 1 ? 'person' : 'people'}</p>
        <p class="big num">${rs(result.cost_family)}</p>
        <div class="bar"><i style="width:${used.toFixed(1)}%"></i></div>
        <p class="num">${rs(left)} left from ${rs(result.budget_family)}</p></div>
      <dl class="facts num">
        <div><dt>Calories a day</dt><dd>${result.targets.kcal.toLocaleString('en-PK')} kcal</dd></div>
        <div><dt>Protein a day</dt><dd>${result.targets.protein} g</dd></div>
        <div><dt>One plate</dt><dd>${result.targets.serving} serving</dd></div>
        <div><dt>Different dishes</dt><dd>${result.distinct}</dd></div></dl>
    </section>
    <section class="week">${result.week.map((day, d) => dayCard(day, d, changed)).join('')}</section>
    <section class="card"><h2>Every total was checked again</h2>
      <p class="muted">A separate checker adds up each recipe after the planner finishes.</p>
      <ul class="checks">${Object.keys(result.checks).map((rule) => `<li class="tag green">${esc(rule)}</li>`).join('')}</ul>
      <p class="small muted" style="margin-top:14px">All amounts are for adults who eat the same plate. Prices are averages and leave out
        gas. This is not medical advice.</p></section>`;
}

function dayCard(day, d, changed) {
  return `<article class="card day"><header><h2>${DAY_NAMES[day.day]}</h2>
      <span class="small muted num">${day.kcal.toLocaleString('en-PK')} kcal, ${day.protein} g protein</span></header>
    ${Object.entries(day.meals).map(([slot, meal]) => `
      <div class="meal${changed.includes(`${d}-${slot}`) ? ' changed' : ''}"><div>
        <p class="slot">${slot}${meal.leftover ? ' <span class="tag">from last night</span>' : ''}</p>
        <p class="name">${esc(fullName(meal))}</p>
        <p class="small muted num">${rs(meal.cost)} each, ${meal.kcal} kcal, ${meal.protein} g</p></div>
        <button class="icon-btn" data-do="swap" data-day="${d}" data-slot="${slot}"
          aria-label="Swap ${DAY_NAMES[day.day]} ${slot}: ${esc(meal.name)}" title="Swap this meal">${SWAP}</button>
      </div>`).join('')}</article>`;
}

function whyView(result) {
  const { lowest_budget: budget, highest_protein: protein, message } = result.why;
  let fix = '';
  if (budget) fix = `<button class="btn" data-do="fix-budget">Use ${rs(budget)} per person</button>`;
  if (protein) fix = `<button class="btn" data-do="fix-protein">Use ${protein} g protein a day</button>`;
  return `<h1>No plan this time, <span>here is why</span></h1>
    <section class="card why"><h2>${esc(message)}</h2>
      <p>We never show a plan that breaks one of your rules.</p>
      ${fix}<a class="btn light" href="#profile">Change my profile</a></section>`;
}

const choice = (name, value, label, checked, type = 'radio') =>
  `<label><input type="${type}" name="${name}" value="${esc(value)}"${checked ? ' checked' : ''}><span>${esc(label)}</span></label>`;

const choices = (title, name, options, current) => `<div class="group" role="radiogroup" aria-label="${title}"><b>${title}</b>
  <div class="choices">${options.map(([value, label]) => choice(name, value, label, String(current) === String(value))).join('')}</div></div>`;

const number = (label, name, value, min, max, step = 1, hint = '') => `<label class="field">${label}
  <input type="number" inputmode="decimal" name="${name}" value="${esc(value)}" min="${min}" max="${max}" step="${step}" required>
  ${hint}</label>`;

export function profileView(meta, user) {
  const p = { ...DEFAULT_PROFILE, ...state.profile };
  const foods = meta?.ingredients.filter((i) => !['oil', 'ghee', 'masala', 'chai_patti', 'lehsan', 'adrak', 'pyaz', 'atta', 'cheeni'].includes(i.id));
  return `<h1>Your family, <span>your budget</span></h1>
    <form id="profile-form">
      <fieldset><legend>Budget</legend><div class="grid">
        ${number('People eating', 'family_size', p.family_size, 1, 15)}
        ${number('Rupees per person a week', 'budget_per_person', p.budget_per_person, 100, 100000, 'any',
    '<small id="family-total"></small>')}</div></fieldset>
      <fieldset><legend>About you</legend>
        ${choices('Goal', 'goal', [['lose', 'Lose weight'], ['maintain', 'Stay the same'], ['gain', 'Gain weight']], p.goal)}
        ${choices('Sex', 'sex', [['female', 'Female'], ['male', 'Male']], p.sex)}
        <div class="grid">${number('Age', 'age', p.age, 18, 80)}
          ${number('Weight in kg', 'weight_kg', p.weight_kg, 35, 200, 0.1)}
          ${number('Height in cm', 'height_cm', p.height_cm, 130, 215, 0.1)}
          <label class="field">Activity<select name="activity">${[['low', 'Mostly sitting'], ['light', 'Some walking'],
    ['medium', 'Exercise 3 to 5 days'], ['high', 'Hard work every day']].map(([v, l]) =>
    `<option value="${v}"${p.activity === v ? ' selected' : ''}>${l}</option>`).join('')}</select></label></div></fieldset>
      <fieldset><legend>Food</legend>
        ${choices('What you eat', 'diet', [['any', 'Everything'], ['egg', 'Eggs, no meat'], ['veg', 'No meat or eggs']], p.diet)}
        ${choices("Lunches from last night's dinner", 'leftovers', [[0, 'None'], [1, '1 day'], [2, '2 days'], [3, '3 days']], p.leftovers)}
        <div class="group"><b>Never use</b><div class="choices">${foods
    ? foods.map((i) => choice('avoid', i.id, i.name, p.avoid.includes(i.id), 'checkbox')).join('')
    : '<span>Connect to the internet to see the list.</span>'}</div></div></fieldset>
      <button class="btn" type="submit">Make my plan</button>
    </form>
    ${accountView(user)}`;
}

function accountView(user) {
  if (user) {
    return `<section class="card empty"><h2>Your account</h2>
      <p class="muted">Signed in as ${esc(user.email)}. Your plan is saved on all your devices.</p>
      <button class="btn light" data-do="sign-out">Sign out</button></section>`;
  }
  return `<form class="card" id="account-form"><h2>Keep your plan on every device</h2>
    <p class="muted">You can use KhanaPlan without an account.</p>
    <div class="grid"><label class="field">Email<input type="email" name="email" autocomplete="email" required></label>
      <label class="field">Password<input type="password" name="password" autocomplete="current-password" minlength="8" required></label></div>
    <div class="choices"><button class="btn" name="action" value="in">Sign in</button>
      <button class="btn light" name="action" value="up">Make an account</button></div></form>`;
}

export function shoppingView() {
  const result = state.result;
  if (!result?.ok) {
    return `<h1>Shopping list</h1><section class="card empty"><p class="muted">Your list appears here when you have a plan.</p>
      <a class="btn" href="#plan">Go to my plan</a></section>`;
  }
  const rest = result.shopping.filter((i) => !state.ticks.includes(i.id)).reduce((sum, i) => sum + i.cost, 0);
  return `<div class="head"><h1>Shopping list, <span>for ${state.profile.family_size}</span></h1>
      <button class="btn light" data-do="share">Share list</button></div>
    <section class="card blue"><p>Still to buy</p><p class="big num" style="font-size:36px;font-weight:750">${rs(rest)}</p>
      <p class="num">from ${rs(result.cost_family)}</p></section>
    <section class="card"><ul class="list">${result.shopping.map((i) => `<li><label class="buy">
      <input type="checkbox" data-tick="${esc(i.id)}"${state.ticks.includes(i.id) ? ' checked' : ''}>
      <span class="name">${esc(i.name)}</span><span class="muted num">${esc(i.amount)}</span>
      <span class="cost num">${rs(i.cost)}</span></label></li>`).join('')}</ul></section>`;
}

export function dishesView(meta) {
  const skipped = state.profile?.skip_dishes ?? [];
  const group = (title, dishes) => `<section class="card"><h2>${title}</h2><ul class="list">${dishes.map((d) => {
    const off = skipped.includes(d.id);
    return `<li class="dish${off ? ' off' : ''}"><div><p class="name"><b>${esc(d.name)}</b>${d.side ? ` + ${esc(d.side)}` : ''}${d.serve_with === 'roti' ? ' + roti' : ''}</p>
      <p class="small muted num">${rs(d.cost)}, ${d.kcal} kcal, ${d.protein} g protein</p></div>
      <button class="btn light" data-do="skip" data-dish="${esc(d.id)}" aria-pressed="${off}" aria-label="${off ? 'Use' : 'Skip'} ${esc(d.name)}">${off ? 'Use again' : 'Skip'}</button>
      <details><summary>Ingredients for 1 person</summary><p class="small muted">${d.ingredients.map((i) => `${esc(i.name)} ${i.grams} g`).join(', ')}</p></details></li>`;
  }).join('')}</ul></section>`;
  return `<h1>30 dishes, <span>one normal plate each</span></h1>
    <p class="muted">Roti is counted separately: ${rs(meta.roti.cost)}, ${meta.roti.kcal} kcal and ${meta.roti.protein} g protein each.</p>
    <div class="two">${group('Breakfast', meta.dishes.filter((d) => d.slots.includes('breakfast')))}
      ${group('Lunch and dinner', meta.dishes.filter((d) => d.slots.includes('lunch')))}</div>`;
}

export function checkView() {
  if (!state.profile) {
    return `<h1>Weekly check</h1><section class="card empty"><p class="muted">Fill in your profile first.</p>
      <a class="btn" href="#profile">Fill in my profile</a></section>`;
  }
  const last = state.checkins[0];
  return `<h1>Weekly check, <span>once every 7 days</span></h1>
    <div class="two"><form class="card" id="check-form"><div class="grid">
        ${number('Weight last week in kg', 'last_weight', last?.weight ?? state.profile.weight_kg, 35, 200, 0.1)}
        ${number('Weight today in kg', 'new_weight', '', 35, 200, 0.1)}
        ${number('Meals eaten outside', 'meals_out', 0, 0, 21)}</div>
      <button class="btn">Check my week</button></form>
    <section class="card"><h2>Your checks</h2>${state.checkins.length ? `<ul class="list">${state.checkins.map((c) => `
      <li class="dish"><div><p class="name"><b class="num">${esc(c.weight)} kg</b> <span class="muted num">${c.change > 0 ? '+' : ''}${esc(c.change)} kg</span></p>
      <p class="small muted">${esc(c.message)}</p></div><span class="small muted num">${new Date(c.at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}</span></li>`).join('')}</ul>`
    : '<p class="muted">Nothing here yet.</p>'}
      ${state.adjust_kcal ? `<p class="tag num">Your plan is ${state.adjust_kcal > 0 ? '+' : ''}${state.adjust_kcal} kcal a day</p>` : ''}</section></div>`;
}

export const loadingView = (text) => `<section class="card empty"><p class="muted">${esc(text)}</p></section>`;
export const errorView = (text) => `<section class="card why"><h2>${esc(text)}</h2><button class="btn" data-do="retry">Try again</button></section>`;
