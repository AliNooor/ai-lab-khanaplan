// Every screen as a function that returns HTML. No network and no events here.
import { DEFAULT_PROFILE, state } from './store.js';

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = (text) => String(text ?? '').replace(/[&<>"']/g, (c) => ESCAPES[c]);
export const rs = (n) => `Rs ${Math.round(n).toLocaleString('en-PK')}`;
const DAY_NAMES = { Mon: 'Monday', Tue: 'Tuesday', Wed: 'Wednesday', Thu: 'Thursday', Fri: 'Friday', Sat: 'Saturday', Sun: 'Sunday' };
const SWAP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12a9 9 0 0 1 15-6.7L21 8M21 3v5h-5M21 12a9 9 0 0 1-15 6.7L3 16M3 21v-5h5"/></svg>';
const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
const ICONS = {
  breakfast: icon('M12 2v6M4.9 10.9l1.4 1.4M2 18h2M20 18h2M17.7 12.3l1.4-1.4M22 22H2M8 6l4-4 4 4M16 18a4 4 0 0 0-8 0'),
  lunch: icon('M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4'),
  dinner: icon('M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z'),
  people: icon('M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8'),
  calendar: icon('M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z'),
  bag: icon('M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4zM3 6h18M16 10a4 4 0 0 1-8 0'),
  shield: icon('M20 13c0 5-3.5 7.5-8 9-4.5-1.5-8-4-8-9V5l8-3 8 3zM9 12l2 2 4-4'),
  alert: icon('M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 8v4M12 16h.01'),
};
const tile = (name) => `<span class="tile">${ICONS[name]}</span>`;

/** A card with one message and one button. */
const note = (name, title, text, action) => `<section class="card empty">${tile(name)}<h2>${title}</h2>
  <p class="muted">${text}</p>${action}</section>`;

export const fullName = (meal) => meal.name + (meal.side ? ` + ${meal.side}` : '') + (meal.roti ? ` + ${meal.roti} roti` : '');

/** Why the saved plan no longer matches the choices made after it. Empty when it still does. */
function outOfDate(result) {
  const skipped = state.profile.skip_dishes ?? [];
  const used = result.week.flatMap((day) => Object.values(day.meals)).find((meal) => skipped.includes(meal.dish_id));
  if (used) return `This week still has ${used.name}, which you skipped.`;
  if (result.made_for && result.made_for.adjust_kcal !== state.adjust_kcal) return 'Your calories changed after your weekly check.';
  return '';
}

const EXAMPLE = [['breakfast', 'Aloo paratha + chai', 59, 550, 16], ['lunch', 'Laal lobia chawal', 70, 673, 22], ['dinner', 'Chanay ki daal + 2 roti', 59, 726, 28]];

const mealText = (slot, name, cost, kcal, protein, note = '') => `${tile(slot)}<div>
        <p class="slot">${slot}${note}</p>
        <p class="name">${esc(name)}</p>
        <p class="small muted num facts-line"><b>${rs(cost)}</b> <span>${kcal} kcal</span> <span>${protein} g protein</span></p></div>`;

export function planView(changed = []) {
  if (!state.profile) {
    return `<div class="welcome"><section class="card hero"><h1>Plan 7 days of home food inside your budget</h1>
        <p>Tell us your budget, family size and goal. You get 21 meals and a shopping list.</p>
        <a class="btn" href="#profile">Fill in my profile</a></section>
      <section class="card day"><header><h2>Example day</h2><span class="small muted">Prices for 1 person</span></header>
        <div class="panel">${EXAMPLE.map((meal) => `<div class="meal">${mealText(...meal)}</div>`).join('')}</div></section></div>`;
  }
  const result = state.result;
  if (!result) {
    return `<h1>Your week</h1>
      ${note('calendar', 'Your profile is saved', 'Next, make a plan for 7 days.', '<button class="btn" data-do="plan">Make my plan</button>')}`;
  }
  if (!result.ok) return whyView(result);

  const used = Math.min(100, (result.cost_family / result.budget_family) * 100);
  const left = result.budget_family - result.cost_family;
  const people = (result.made_for?.profile ?? state.profile).family_size;
  const old = outOfDate(result);
  return `<h1>Your week</h1>
    ${old ? `<section class="card notice">${tile('alert')}<p><b>${esc(old)}</b> Make a new plan to update it.</p>
      <button class="btn" data-do="plan">Make a new plan</button></section>` : ''}
    <section class="card hero">
      <div class="row"><div><p>Groceries for ${people} ${people === 1 ? 'person' : 'people'}</p>
        <p class="big num">${rs(result.cost_family)}</p></div>
        <a class="btn" href="#profile">Change budget</a></div>
      <div class="bar"><i style="width:${used.toFixed(1)}%"></i></div>
      <p class="num ends"><b>${rs(left)} left</b><span>Budget ${rs(result.budget_family)}</span></p>
      <dl class="facts num">
        <div><dt>Calories a day</dt><dd>${result.targets.kcal.toLocaleString('en-PK')} kcal</dd></div>
        <div><dt>Protein a day</dt><dd>${result.targets.protein} g</dd></div>
        <div><dt>One plate</dt><dd>${result.targets.serving} serving</dd></div>
        <div><dt>Different dishes</dt><dd>${result.distinct}</dd></div></dl>
    </section>
    <p class="small muted">Meal prices are for 1 person. Use the arrows to swap a meal.</p>
    <section class="week">${result.week.map((day, d) => dayCard(day, d, changed)).join('')}
    <section class="card checked">${tile('shield')}<h2>Every total was checked again</h2>
      <p class="muted">A separate checker adds up each recipe after the planner finishes.</p>
      <ul class="checks">${Object.keys(result.checks).map((rule) => `<li class="tag green">${esc(rule)}</li>`).join('')}</ul>
      <p class="small muted">All amounts are for adults who eat the same plate. Prices are averages and leave out
        gas. This is not medical advice.</p></section></section>`;
}

function dayCard(day, d, changed) {
  return `<article class="card day"><header><h2>${DAY_NAMES[day.day]}</h2>
      <span class="small muted num">${day.kcal.toLocaleString('en-PK')} kcal, ${day.protein} g protein</span></header>
    <div class="panel">${Object.entries(day.meals).map(([slot, meal]) => `
      <div class="meal${changed.includes(`${d}-${slot}`) ? ' changed' : ''}">
        ${mealText(slot, fullName(meal), meal.cost, meal.kcal, meal.protein, meal.leftover ? ' <span class="tag">From last night</span>' : '')}
        <button class="icon-btn" data-do="swap" data-day="${d}" data-slot="${slot}"
          aria-label="Swap ${DAY_NAMES[day.day]} ${slot}: ${esc(meal.name)}" title="Swap this meal">${SWAP}</button>
      </div>`).join('')}</div></article>`;
}

function whyView(result) {
  const { lowest_budget: budget, highest_protein: protein, message } = result.why;
  let fix = '';
  if (budget) fix = `<button class="btn" data-do="fix-budget">Use ${rs(budget)} per person</button>`;
  if (protein) fix = `<button class="btn" data-do="fix-protein">Use ${protein} g protein a day</button>`;
  return `<h1>No plan this time</h1>
    <section class="card why">${tile('alert')}<h2>${esc(message)}</h2>
      <p>We never show a plan that breaks one of your rules.</p>
      <div class="actions">${fix}<a class="btn light" href="#profile">Change my profile</a></div></section>`;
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
  return `<h1>Your profile</h1>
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
        ${choices("Lunches from last night's dinner", 'leftovers', [[0, 'None'], [1, 'At least 1'], [2, 'At least 2'], [3, 'At least 3']], p.leftovers)}
        <div class="group"><b>Never use</b><div class="choices">${foods
    ? foods.map((i) => choice('avoid', i.id, i.name, p.avoid.includes(i.id), 'checkbox')).join('')
    : '<span>Connect to the internet to see the list.</span>'}</div></div></fieldset>
      <button class="btn wide" type="submit">Make my plan</button>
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
    <div class="actions"><button class="btn" name="action" value="in">Sign in</button>
      <button class="btn light" name="action" value="up">Make an account</button></div></form>`;
}

export function shoppingView() {
  const result = state.result;
  if (!result?.ok) {
    return `<h1>Shopping list</h1>${note('bag', 'No list yet', 'Your list appears here when you have a plan.', '<a class="btn" href="#plan">Go to my plan</a>')}`;
  }
  const people = (result.made_for?.profile ?? state.profile).family_size;
  const total = result.shopping.reduce((sum, i) => sum + i.cost, 0);
  const rest = result.shopping.filter((i) => !state.ticks.includes(i.id)).reduce((sum, i) => sum + i.cost, 0);
  return `<h1>Shopping list</h1>
    <section class="card hero"><div class="row"><div><p>Still to buy for ${people} ${people === 1 ? 'person' : 'people'}</p><p class="big num">${rs(rest)}</p></div>
        <button class="btn" data-do="share">Share list</button></div>
      <div class="bar"><i style="width:${(100 - rest / total * 100).toFixed(1)}%"></i></div>
      <p class="num ends"><b>${state.ticks.length} of ${result.shopping.length} bought</b><span>Total ${rs(result.cost_family)}</span></p></section>
    <section class="card rows"><div class="panel"><ul class="list wide-list">${result.shopping.map((i) => `<li><label class="buy">
      <input type="checkbox" data-tick="${esc(i.id)}"${state.ticks.includes(i.id) ? ' checked' : ''}>
      <span class="name">${esc(i.name)}</span><span class="muted num">${esc(i.amount)}</span>
      <span class="cost num">${rs(i.cost)}</span></label></li>`).join('')}</ul></div></section>`;
}

export function dishesView(meta) {
  const skipped = state.profile?.skip_dishes ?? [];
  const group = (title, dishes) => `<section class="card rows"><h2>${title}</h2><div class="panel"><ul class="list">${dishes.map((d) => {
    const off = skipped.includes(d.id);
    return `<li class="dish${off ? ' off' : ''}"><div><p class="name"><b>${esc(d.name)}</b>${d.side ? ` + ${esc(d.side)}` : ''}${d.serve_with === 'roti' ? ' + roti' : ''}</p>
      <p class="small muted num facts-line"><b>${rs(d.cost)}</b> <span>${d.kcal} kcal</span> <span>${d.protein} g protein</span></p></div>
      <button class="btn light slim" data-do="skip" data-dish="${esc(d.id)}" aria-pressed="${off}" aria-label="${off ? 'Use' : 'Skip'} ${esc(d.name)}">${off ? 'Use again' : 'Skip'}</button>
      <details><summary>Ingredients for 1 person</summary><p class="small muted">${d.ingredients.map((i) => `${esc(i.name)} ${i.grams} g`).join(', ')}</p></details></li>`;
  }).join('')}</ul></div></section>`;
  return `<h1>30 dishes</h1>
    <p class="muted">Amounts are for one normal plate. Roti is counted separately: ${rs(meta.roti.cost)}, ${meta.roti.kcal} kcal and ${meta.roti.protein} g protein each.</p>
    <div class="two">${group('Breakfast', meta.dishes.filter((d) => d.slots.includes('breakfast')))}
      ${group('Lunch and dinner', meta.dishes.filter((d) => d.slots.includes('lunch')))}</div>`;
}

export function checkView() {
  if (!state.profile) {
    return `<h1>Weekly check</h1>${note('people', 'No profile yet', 'Fill in your profile first.', '<a class="btn" href="#profile">Fill in my profile</a>')}`;
  }
  const last = state.checkins[0];
  return `<h1>Weekly check</h1>
    <p class="muted">Do this once every 7 days.</p>
    <div class="two"><form class="card" id="check-form"><div class="grid">
        ${number('Weight last week in kg', 'last_weight', last?.weight ?? state.profile.weight_kg, 35, 200, 0.1)}
        ${number('Weight today in kg', 'new_weight', '', 35, 200, 0.1)}
        ${number('Meals eaten outside', 'meals_out', 0, 0, 21)}</div>
      <button class="btn">Check my week</button></form>
    <section class="card checks-card"><h2>Your checks</h2>${state.checkins.length ? `<ul class="list">${state.checkins.map((c) => `
      <li class="dish"><div><p class="name"><b class="num">${esc(c.weight)} kg</b> <span class="muted num">${c.change > 0 ? '+' : ''}${esc(c.change)} kg</span></p>
      <p class="small muted">${esc(c.message)}</p></div><span class="small muted num">${new Date(c.at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}</span></li>`).join('')}</ul>`
    : '<p class="muted">Nothing here yet. Your first check will show here.</p>'}
      ${state.adjust_kcal ? `<p class="tag num">Your plans now use ${Math.abs(state.adjust_kcal)} kcal ${state.adjust_kcal > 0 ? 'more' : 'less'} a day</p>` : ''}</section></div>`;
}

export const loadingView = (text) => `<section class="card loading" role="status"><p class="muted">${esc(text)}</p>${'<i></i>'.repeat(5)}</section>`;
export const errorView = (text) => `<section class="card why"><h2>${esc(text)}</h2><button class="btn" data-do="retry">Try again</button></section>`;
