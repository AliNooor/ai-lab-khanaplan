// Optional account: keeps the same plan on the phone and the computer.
import { SUPABASE_KEY, SUPABASE_URL, SITE_URL } from './config.js';
import { clearState, onSave, replaceState, state } from './store.js';

let client;
export let user = null;

/** The Supabase library is big, so it loads only when it is needed. */
async function connect() {
  if (client) return client;
  if (!window.supabase) {
    await new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = '/vendor/supabase.js';
      script.onload = resolve;
      script.onerror = () => reject(new Error('Could not load sign in. Please try again.'));
      document.head.append(script);
    });
  }
  client = window.supabase.createClient(SUPABASE_URL, SUPABASE_KEY);
  return client;
}

/** On start: pick up an earlier sign in, or one from the link in the confirmation email. */
export async function resume() {
  const signedInBefore = Object.keys(localStorage).some((key) => key.startsWith('sb-'));
  if (!signedInBefore && !location.hash.includes('access_token')) return false;
  const { data } = await (await connect()).auth.getSession();
  user = data.session?.user ?? null;
  if (user) await pull();
  return Boolean(user);
}

export async function signIn(email, password) {
  const { data, error } = await (await connect()).auth.signInWithPassword({ email, password });
  if (error) throw new Error(friendly(error));
  user = data.user;
  await pull();
}

/** Returns true when the user must first open the link in the email. */
export async function signUp(email, password) {
  const { data, error } = await (await connect()).auth.signUp({
    email, password, options: { emailRedirectTo: SITE_URL },
  });
  if (error) throw new Error(friendly(error));
  if (!data.session) return true;
  user = data.user;
  await pull();
  return false;
}

export async function signOut() {
  await push();
  await client.auth.signOut();
  user = null;
  clearState(); // the next person on this device must not see this plan
}

function friendly(error) {
  const text = error.message ?? '';
  if (/invalid login/i.test(text)) return 'Wrong email or password.';
  if (/not confirmed/i.test(text)) return 'Please open the link in your email first.';
  if (/already registered/i.test(text)) return 'This email already has an account. Please sign in.';
  if (/rate limit/i.test(text)) return 'Too many tries. Please wait an hour and try again.';
  if (/password/i.test(text)) return 'Please use a longer password.';
  if (/fetch/i.test(text)) return 'No internet connection.';
  return 'Sign in did not work. Please try again.';
}

/** The newer copy wins: the one on this device or the one in the account. */
async function pull() {
  const { data, error } = await client.from('user_state').select('state').maybeSingle();
  if (error) return;
  if (data && (data.state.saved_at ?? 0) >= state.saved_at) replaceState(data.state);
  else await push();
}

async function push() {
  if (!user) return;
  await client.from('user_state').upsert({ user_id: user.id, state, updated_at: new Date().toISOString() });
}

let timer;
onSave(() => {
  if (!user) return;
  clearTimeout(timer);
  timer = setTimeout(() => push().catch(() => {}), 800);
});

export async function logCheckin(entry) {
  if (!user) return;
  await client.from('checkins').insert({
    weight_kg: entry.weight, meals_out: entry.meals_out, rule: entry.rule, adjust_kcal: entry.adjust_kcal,
  });
}
