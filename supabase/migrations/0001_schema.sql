-- Dish and price data: everyone can read it, nobody can change it from the app.
create table public.ingredients (
  id text primary key,
  name text not null,
  market_price numeric not null check (market_price > 0),
  pack_kg numeric not null check (pack_kg > 0),
  adjust numeric not null check (adjust > 0),
  source text not null,
  price_date date not null,
  kcal numeric not null check (kcal >= 0),
  protein numeric not null check (protein >= 0),
  edible_share numeric not null check (edible_share > 0 and edible_share <= 1)
);
create table public.dishes (
  id text primary key,
  name text not null,
  side text not null default '',
  slots text not null,
  serve_with text not null check (serve_with in ('roti', 'chawal', 'none')),
  diet text not null check (diet in ('veg', 'egg', 'meat'))
);
create table public.dish_ingredients (
  dish_id text not null references public.dishes on delete cascade,
  ingredient_id text not null references public.ingredients,
  grams numeric not null check (grams > 0),
  primary key (dish_id, ingredient_id)
);
create index dish_ingredients_ingredient_idx on public.dish_ingredients (ingredient_id);

-- User data: each person sees only their own rows.
create table public.user_state (
  user_id uuid primary key default auth.uid() references auth.users on delete cascade,
  state jsonb not null check (jsonb_typeof(state) = 'object' and pg_column_size(state) < 100000),
  updated_at timestamptz not null default now()
);
create table public.checkins (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  weight_kg numeric not null check (weight_kg between 35 and 200),
  meals_out int not null check (meals_out between 0 and 21),
  rule text not null check (length(rule) < 60),
  adjust_kcal int not null check (adjust_kcal between -450 and 450),
  created_at timestamptz not null default now()
);
create index checkins_user_idx on public.checkins (user_id, created_at desc);

alter table public.ingredients enable row level security;
alter table public.dishes enable row level security;
alter table public.dish_ingredients enable row level security;
alter table public.user_state enable row level security;
alter table public.checkins enable row level security;

create policy "anyone can read" on public.ingredients for select to anon, authenticated using (true);
create policy "anyone can read" on public.dishes for select to anon, authenticated using (true);
create policy "anyone can read" on public.dish_ingredients for select to anon, authenticated using (true);
create policy "own state" on public.user_state for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "read own checkins" on public.checkins for select to authenticated using ((select auth.uid()) = user_id);
create policy "add own checkins" on public.checkins for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "delete own checkins" on public.checkins for delete to authenticated using ((select auth.uid()) = user_id);

revoke all on public.ingredients, public.dishes, public.dish_ingredients, public.user_state, public.checkins from anon, authenticated;
grant select on public.ingredients, public.dishes, public.dish_ingredients to anon, authenticated;
grant select, insert, update, delete on public.user_state to authenticated;
grant select, insert, delete on public.checkins to authenticated;
