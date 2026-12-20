import { API } from './config.js';

/** Call the Python API. Throws an Error with a message that can be shown to the user. */
async function call(path, body) {
  let response;
  try {
    response = await fetch(API + path, {
      method: body ? 'POST' : 'GET',
      headers: body ? { 'content-type': 'application/json' } : {},
      body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(30000),
    });
  } catch (error) {
    throw new Error(error.name === 'TimeoutError' ? 'That took too long. Please try again.'
      : 'No internet connection. Your saved plan still works.');
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) throw new Error(data?.error ?? 'Something went wrong on our side. Please try again.');
  return data;
}

export const getPlan = (profile, adjust_kcal) => call('/api/plan', { profile, adjust_kcal });
export const swapMeal = (body) => call('/api/swap', body);
export const checkIn = (body) => call('/api/checkin', body);

let metaCache;
/** The 30 dishes and their ingredients. Loaded once. */
export function getMeta() {
  metaCache ??= call('/api/meta').catch((error) => { metaCache = undefined; throw error; });
  return metaCache;
}
