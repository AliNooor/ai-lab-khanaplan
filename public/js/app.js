// Connects the screens, the API and the saved state.
import * as account from './account.js';
import { checkIn, getMeta, getPlan, swapMeal } from './api.js';
import { IN_APP } from './config.js';
import { DEFAULT_PROFILE, save, state } from './store.js';
import { checkView, dishesView, errorView, loadingView, planView, profileView, rs, shoppingView } from './views.js';

const view = document.getElementById('view');
const PAGES = ['plan', 'shopping', 'dishes', 'check', 'profile'];
const page = () => (PAGES.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'plan');

let toastTimer;
function toast(text) {
  const box = document.getElementById('toast');
  box.textContent = text;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.textContent = ''; }, 4500);
}

async function render({ changed = [], keepScroll = true } = {}) {
  const now = page();
  document.querySelectorAll('#tabs a').forEach((a) => {
    if (a.hash === `#${now}`) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  if (now === 'plan') view.innerHTML = planView(changed);
  if (now === 'shopping') view.innerHTML = shoppingView();
  if (now === 'check') view.innerHTML = checkView();
  if (now === 'dishes' || now === 'profile') {
    view.innerHTML = loadingView('Loading the dishes');
    const meta = await getMeta().catch((error) => error);
    if (page() !== now) return; // the user already moved on
    const failed = meta instanceof Error;
    if (now === 'dishes') view.innerHTML = failed ? errorView(meta.message) : dishesView(meta);
    else {
      view.innerHTML = profileView(failed ? null : meta, account.user);
      showFamilyTotal();
    }
  }
  if (!keepScroll) window.scrollTo(0, 0);
}

/** Go to a page, or draw it again when it is already open. */
function open(name) {
  if (page() === name) render({ keepScroll: false });
  else location.hash = name;
}

async function makePlan(profile, button) {
  await working(button, 'Planning your week', async () => {
    const result = await getPlan(profile, state.adjust_kcal);
    result.made_for = { profile, adjust_kcal: state.adjust_kcal };
    save({ profile, result, ticks: [], rejected: {} });
    open('plan');
  });
}

/** Lock the button while waiting and show any error as a message. */
async function working(button, label, task) {
  const before = button?.innerHTML;
  if (button) {
    button.disabled = true;
    button.classList.add('busy');
    if (label) button.textContent = label;
  }
  try {
    await task();
  } catch (error) {
    toast(error.message);
  } finally {
    if (button) {
      button.disabled = false;
      button.classList.remove('busy');
      button.innerHTML = before;
    }
  }
}

async function swap(button) {
  const { day, slot } = button.dataset;
  const key = `${day}-${slot}`;
  const old = state.result.week;
  const rejected = [...(state.rejected[key] ?? []), old[day].meals[slot].dish_id];
  await working(button, '', async () => {
    // The profile may have changed since. The week must still follow the rules it was made for.
    const made_for = state.result.made_for ?? { profile: state.profile, adjust_kcal: state.adjust_kcal };
    const result = await swapMeal({
      ...made_for, week: old.map((d) => d.meals), day: Number(day), slot, rejected: [...rejected, ...(state.profile.skip_dishes ?? [])],
    });
    result.made_for = made_for;
    if (!result.ok) {
      const name = old[day].meals[slot].name;
      if (await ask(`No other dish fits here without breaking a rule. Make a new week without ${name}?`, 'Make a new week')) {
        await makePlan({ ...state.profile, skip_dishes: [...new Set([...(state.profile.skip_dishes ?? []), old[day].meals[slot].dish_id])] });
      }
      return;
    }
    const changed = Object.keys(result.week[day].meals).filter((s) => result.week[day].meals[s].dish_id !== old[day].meals[s].dish_id);
    const difference = result.cost_family - state.result.cost_family;
    // Something already bought stays ticked, unless the new meal needs more of it.
    const cost = Object.fromEntries(state.result.shopping.map((i) => [i.id, i.cost]));
    const ticks = result.shopping.filter((i) => state.ticks.includes(i.id) && i.cost <= cost[i.id]).map((i) => i.id);
    save({ result, ticks, rejected: { ...state.rejected, [key]: rejected } });
    await render({ changed: changed.map((s) => `${day}-${s}`) });
    view.querySelector(`[data-day="${day}"][data-slot="${slot}"]`)?.focus({ preventScroll: true });
    const price = difference ? `${rs(Math.abs(difference))} ${difference > 0 ? 'more' : 'less'}` : 'same cost';
    toast(changed.length > 1 ? `Swapped. ${changed.length} meals of that day changed to keep your rules, ${price}.`
      : `Swapped: ${result.week[day].meals[slot].name}, ${price}.`);
  });
}

function readProfile(form) {
  const data = new FormData(form);
  const numbers = ['family_size', 'budget_per_person', 'age', 'weight_kg', 'height_cm', 'leftovers'];
  const profile = { ...DEFAULT_PROFILE, skip_dishes: state.profile?.skip_dishes ?? [] };
  for (const name of ['goal', 'sex', 'activity', 'diet', ...numbers]) {
    profile[name] = numbers.includes(name) ? Number(data.get(name)) : data.get(name);
  }
  // Without internet the list of foods is missing, so keep the earlier choice.
  profile.avoid = form.querySelector('[name=avoid]') ? data.getAll('avoid') : state.profile?.avoid ?? [];
  return profile; // a lower protein target is dropped here, because weight or goal may have changed
}

function showFamilyTotal() {
  const form = document.getElementById('profile-form');
  const total = form.family_size.value * form.budget_per_person.value;
  document.getElementById('family-total').textContent = total ? `${rs(total)} a week for the family` : '';
}

/** Ask a yes or no question. Resolves to true for yes. */
function ask(question, yes) {
  const box = document.getElementById('ask');
  box.querySelector('p').textContent = question;
  box.querySelector('[value=yes]').textContent = yes;
  box.returnValue = '';
  box.showModal();
  return new Promise((done) => {
    box.addEventListener('close', () => done(box.returnValue === 'yes'), { once: true });
  });
}

async function toggleDish(id) {
  if (!state.profile) return toast('Fill in your profile first.');
  const skipped = state.profile.skip_dishes ?? [];
  const off = skipped.includes(id);
  save({ profile: { ...state.profile, skip_dishes: off ? skipped.filter((d) => d !== id) : [...skipped, id] } });
  await render();
  return toast(off ? 'This dish can be used again.' : 'Skipped. New plans will leave it out.');
}

async function share() {
  const text = `KhanaPlan shopping list\n${state.result.shopping.map((i) => `- ${i.name}: ${i.amount}`).join('\n')}`;
  try {
    if (navigator.share) await navigator.share({ title: 'Shopping list', text });
    else {
      await navigator.clipboard.writeText(text);
      toast('List copied.');
    }
  } catch (error) {
    if (error.name !== 'AbortError') toast('Sharing did not work on this device.');
  }
}

const ACTIONS = {
  plan: (button) => makePlan(state.profile, button),
  swap,
  share,
  retry: () => render(),
  skip: (button) => toggleDish(button.dataset.dish),
  'fix-budget': (button) => makePlan({ ...state.profile, budget_per_person: state.result.why.lowest_budget }, button),
  'fix-protein': (button) => makePlan({ ...state.profile, protein_goal: state.result.why.highest_protein }, button),
  'sign-out': (button) => working(button, 'Signing out', async () => { await account.signOut(); open('plan'); }),
};

view.addEventListener('click', (event) => {
  const button = event.target.closest('[data-do]');
  if (button) ACTIONS[button.dataset.do](button);
});

view.addEventListener('input', (event) => {
  if (event.target.form?.id === 'profile-form') showFamilyTotal();
});

view.addEventListener('change', (event) => {
  const id = event.target.dataset.tick;
  if (!id) return;
  save({ ticks: event.target.checked ? [...state.ticks, id] : state.ticks.filter((t) => t !== id) });
  render().then(() => view.querySelector(`[data-tick="${id}"]`)?.focus({ preventScroll: true }));
});

view.addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target;
  const button = event.submitter;
  if (form.id === 'profile-form') makePlan(readProfile(form), button);
  if (form.id === 'check-form') runCheck(form, button);
  if (form.id === 'account-form') {
    const { email, password } = form;
    working(button, 'Please wait', async () => {
      if (button.value === 'up' && await account.signUp(email.value, password.value)) {
        toast('Open the link in your email, then sign in here.');
        return;
      }
      if (button.value === 'in') await account.signIn(email.value, password.value);
      open('plan');
      setTimeout(() => toast('Signed in. Your plan is saved to your account.'));
    });
  }
});

async function runCheck(form, button) {
  const [last_weight, new_weight, meals_out] = ['last_weight', 'new_weight', 'meals_out'].map((n) => Number(form[n].value));
  await working(button, 'Checking', async () => {
    const answer = await checkIn({ goal: state.profile.goal, last_weight, new_weight, meals_out });
    const adjust_kcal = Math.max(-450, Math.min(450, state.adjust_kcal + answer.adjust_kcal));
    const entry = { at: Date.now(), weight: new_weight, change: answer.change_kg, meals_out, message: answer.message, rule: answer.rule };
    const profile = { ...state.profile, weight_kg: new_weight };
    // The old plan stays until the user asks for a new one (see outOfDate in views.js).
    save({ adjust_kcal, profile, checkins: [entry, ...state.checkins].slice(0, 26) });
    account.logCheckin({ ...entry, adjust_kcal: answer.adjust_kcal }).catch(() => {});
    await render();
    toast(answer.adjust_kcal ? `${answer.message} Make a new plan to use it.` : answer.message);
  });
}

window.addEventListener('hashchange', () => {
  document.getElementById('toast').textContent = '';
  render({ keepScroll: false });
});

if ('serviceWorker' in navigator && !IN_APP) navigator.serviceWorker.register('/sw.js').catch(() => {});

render();
account.resume().then((signedIn) => { if (signedIn) render(); }).catch(() => {});
