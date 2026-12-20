// Everything the app remembers. It is kept on the device, and copied to the
// account when the user is signed in (see account.js).
const KEY = 'khanaplan';

export const DEFAULT_PROFILE = {
  goal: 'maintain', sex: 'female', age: 30, weight_kg: 65, height_cm: 160, activity: 'light',
  family_size: 4, budget_per_person: 2500, diet: 'any', avoid: [], skip_dishes: [], leftovers: 0, protein_goal: null,
};

const EMPTY = {
  profile: null,     // answers from the profile form
  result: null,      // last answer of /api/plan
  adjust_kcal: 0,    // from the weekly check
  ticks: [],         // bought items on the shopping list
  rejected: {},      // "day-slot": dishes the user swapped away
  checkins: [],      // newest first
  saved_at: 0,
};

function read() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    return saved && typeof saved === 'object' ? { ...EMPTY, ...saved } : { ...EMPTY };
  } catch {
    return { ...EMPTY };
  }
}

export const state = read();
const listeners = [];
export const onSave = (fn) => listeners.push(fn);

export function save(changes = {}) {
  Object.assign(state, changes, { saved_at: Date.now() });
  write();
  listeners.forEach((fn) => fn());
}

/** Use the copy from the account. Does not count as a new change. */
export function replaceState(remote) {
  Object.assign(state, EMPTY, remote);
  write();
}

export function clearState() {
  Object.assign(state, EMPTY);
  write();
}

function write() {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    // Private mode or a full phone: the app still works until it is closed.
  }
}
