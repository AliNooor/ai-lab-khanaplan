// The Android app opens the pages from inside the phone, so it needs the full address of the site.
export const SITE_URL = 'https://ai-lab-khanaplan.vercel.app';
export const IN_APP = Boolean(window.Capacitor?.isNativePlatform?.());
export const API = IN_APP ? SITE_URL : '';

// Supabase is reached through our own address (see /sb in vercel.json), because some
// internet providers block supabase.co. The key is the publishable one: it is meant to be
// seen, and the row level security rules in supabase/migrations protect the data.
export const SUPABASE_URL = `${IN_APP ? SITE_URL : location.origin}/sb`;
export const SUPABASE_KEY = 'sb_publishable_KlK5QBvFjfPR7OHRz5M2pw_A1lIetvE';
