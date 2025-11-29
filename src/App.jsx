// CalorieFlow React App
// Single-file React component (default export)
// Usage:
// 1) Create a new React app (Vite or CRA).
//    For Vite: npm create vite@latest calorieflow -- --template react
// 2) Replace src/App.jsx with this file's content.
// 3) (Optional) Install Tailwind and enable it, or the component will still work with its inline styles.
// 4) npm install && npm run dev (Vite) or npm start (CRA)

import React, { useEffect, useState, useMemo } from 'react';

// ---------- Small sample food database ----------
// You can later replace this with an API call to a nutrition database (USDA, Edamam, etc.)
const FOOD_DB = [
  { name: 'Rice (1 cup cooked)', calories: 206 },
  { name: 'Apple (medium)', calories: 95 },
  { name: 'Banana (medium)', calories: 105 },
  { name: 'Boiled Potato (1 medium)', calories: 161 },
  { name: 'Chicken Breast (100g)', calories: 165 },
  { name: 'Paneer (100g)', calories: 265 },
  { name: 'Dal (1 cup)', calories: 198 },
  { name: 'Chapati (1 medium)', calories: 120 },
  { name: 'Egg (1 large)', calories: 72 },
  { name: 'Milk (1 cup)', calories: 103 },
  { name: 'Oats (1/2 cup dry)', calories: 150 },
  { name: 'Almonds (10 pcs)', calories: 70 },
  { name: 'Gulab Jamun (1 piece)', calories: 150 },
  { name: 'Samosa (1 medium)', calories: 262 }
];

// ---------- Helpers ----------
const saveLocal = (key, value) => localStorage.setItem(key, JSON.stringify(value));
const loadLocal = (key, fallback) => {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (e) {
    return fallback;
  }
};

const fuzzyFilter = (q, items) => {
  if (!q) return items.slice(0, 6);
  const s = q.toLowerCase();
  return items
    .map((it) => ({ it, score: it.name.toLowerCase().includes(s) ? 0 : 1 }))
    .sort((a, b) => a.score - b.score)
    .map((x) => x.it)
    .filter((it) => it.name.toLowerCase().includes(s))
    .slice(0, 6);
};

// ---------- Main App ----------
export default function App() {
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState([]);
  const [selectedFood, setSelectedFood] = useState(null);
  const [quantity, setQuantity] = useState(1);
  const [targetCalories, setTargetCalories] = useState(() => loadLocal('cf_target', 2000));
  const [todayMeals, setTodayMeals] = useState(() => loadLocal('cf_today', []));

  useEffect(() => {
    setSuggestions(fuzzyFilter(query, FOOD_DB));
  }, [query]);

  useEffect(() => saveLocal('cf_target', targetCalories), [targetCalories]);
  useEffect(() => saveLocal('cf_today', todayMeals), [todayMeals]);

  const totalCalories = useMemo(() => {
    return todayMeals.reduce((s, m) => s + m.calories * m.quantity, 0);
  }, [todayMeals]);

  const percent = Math.min(100, Math.round((totalCalories / targetCalories) * 100));

  const ringColor = percent >= 110 ? '#e74c3c' : percent >= 85 ? '#f1c40f' : '#27ae60';

  function addToToday(food, qty) {
    if (!food) return;
    // Merge if same food exists (simple logic)
    setTodayMeals((prev) => {
      const exists = prev.find((p) => p.name === food.name);
      if (exists) {
        return prev.map((p) => (p.name === food.name ? { ...p, quantity: p.quantity + qty } : p));
      }
      return [...prev, { ...food, quantity: qty }];
    });
    setQuery('');
    setSelectedFood(null);
    setQuantity(1);
  }

  function removeMeal(index) {
    setTodayMeals((prev) => prev.filter((_, i) => i !== index));
  }

  function clearToday() {
    if (confirm('Clear today\'s meals?')) setTodayMeals([]);
  }

  // ---------- UI ----------
  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <div style={styles.logo}>🥗</div>
        <h1 style={styles.title}>CalorieFlow</h1>
        <button style={styles.settings} onClick={() => {
          const val = prompt('Set your daily target calories', String(targetCalories));
          const num = parseInt(val || '', 10);
          if (!isNaN(num) && num > 0) setTargetCalories(num);
        }}>⚙</button>
      </header>

      <section style={styles.hero}>
        <h2 style={{margin:0}}>Today's Progress</h2>
        <p style={{color:'#4b5563'}}>You're doing great! Keep it up.</p>

        <div style={styles.ringWrap}>
          <svg width="220" height="220">
            <defs>
              <linearGradient id="grad" x1="0%" x2="100%">
                <stop offset="0%" stopColor="#34d399" />
                <stop offset="100%" stopColor="#06b6d4" />
              </linearGradient>
            </defs>
            <circle cx="110" cy="110" r="90" stroke="#ecfdf5" strokeWidth="22" fill="none" />
            <circle
              cx="110"
              cy="110"
              r="90"
              stroke={ringColor}
              strokeWidth="22"
              fill="none"
              strokeDasharray={`${Math.PI * 2 * 90}`}
              strokeDashoffset={`${Math.PI * 2 * 90 * (1 - percent / 100)}`}
              strokeLinecap="round"
              transform="rotate(-90 110 110)"
            />
            <text x="110" y="110" textAnchor="middle" dominantBaseline="middle" style={{fontSize:32, fill:'#065f46'}}>
              {totalCalories}
            </text>
            <text x="110" y="140" textAnchor="middle" style={{fontSize:12, fill:'#065f46'}}>
              / {targetCalories} kcal
            </text>
          </svg>
        </div>
      </section>

      <section style={styles.logSection}>
        <h3 style={styles.sectionTitle}>Log Meal</h3>
        <div style={styles.searchBox}>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="What did you eat? (try 'rice', 'apple', 'chicken')"
            style={styles.input}
          />
          <div style={styles.sugWrap}>
            {suggestions.map((s) => (
              <div key={s.name} style={styles.sugItem} onClick={() => { setSelectedFood(s); setQuery(s.name); setSuggestions([]); }}>
                <div>{s.name}</div>
                <div style={{opacity:0.7}}>{s.calories} kcal</div>
              </div>
            ))}
            {query && suggestions.length === 0 && (
              <div style={styles.sugItem}>No results — try using the sample names</div>
            )}
          </div>
        </div>

        <div style={styles.addRow}>
          <div style={{display:'flex', gap:8, alignItems:'center'}}>
            <label>Quantity</label>
            <input type="number" min="0.25" step="0.25" value={quantity} onChange={(e) => setQuantity(parseFloat(e.target.value) || 1)} style={styles.qty} />
          </div>

          <div>
            <button style={styles.btn} onClick={() => {
              // find best match from DB or create a quick entry
              const dbMatch = FOOD_DB.find((f)=> f.name.toLowerCase() === query.toLowerCase() || (selectedFood && f.name===selectedFood.name));
              if (dbMatch) {
                addToToday(dbMatch, quantity);
              } else if (query.trim()) {
                // Create a quick custom food with manual calorie input
                const manual = prompt('No exact match found. Enter average calories for "' + query + '" (per unit):', '100');
                const cal = parseInt(manual || '', 10);
                if (!isNaN(cal)) {
                  const custom = { name: query.trim(), calories: cal };
                  addToToday(custom, quantity);
                }
              } else {
                alert('Please choose or type a food item.');
              }
            }}>Add to Today</button>

            <button style={{...styles.btn, marginLeft:8, background:'#94a3b8'}} onClick={() => {
              // quick-add suggested selectedFood (doesn't add to today's list)
              if (selectedFood) {
                alert(`${selectedFood.name} — avg ${selectedFood.calories} kcal per unit`);
              } else {
                alert('Select a suggestion to see average calories.');
              }
            }}>Show Avg</button>
          </div>
        </div>
      </section>
      

      <section style={styles.mealsSection}>
        <div style={{display:'flex', alignItems:'center', justifyContent:'space-between'}}>
          <h3 style={styles.sectionTitle}>Today's Meals</h3>
          <div style={{color:'#374151', background:'#f1f5f9', padding:'6px 10px', borderRadius:18}}>{todayMeals.length} entries</div>
        </div>

        {todayMeals.length === 0 ? (
          <div style={styles.empty}>No meals logged yet today.</div>
        ) : (
          <div style={styles.mealList}>
            {todayMeals.map((m, i) => (
              <div key={m.name + i} style={styles.mealItem}>
                <div>
                  <div style={{fontWeight:600}}>{m.name}</div>
                  <div style={{opacity:0.7}}>{m.calories} kcal × {m.quantity} = <strong>{Math.round(m.calories * m.quantity)}</strong></div>
                </div>
                <div style={{display:'flex', gap:8, alignItems:'center'}}>
                  <button style={styles.smallBtn} onClick={() => {
                    const delta = prompt('Enter quantity to add or subtract (use negative to subtract)', '1');
                    const num = parseFloat(delta || '0');
                    if (!isNaN(num) && num !== 0) {
                      setTodayMeals((prev) => prev.map((p, idx) => idx === i ? { ...p, quantity: Math.max(0.25, p.quantity + num) } : p));
                    }
                  }}>Edit Qty</button>
                  <button style={styles.smallBtnDanger} onClick={() => removeMeal(i)}>Remove</button>
                </div>
              </div>
            ))}

            <div style={{display:'flex', justifyContent:'space-between', marginTop:12}}>
              <div style={{fontWeight:700}}>Total: {totalCalories} kcal</div>
              <div style={{display:'flex', gap:8}}>
                <button style={styles.btnAlt} onClick={() => { navigator.clipboard?.writeText(JSON.stringify(todayMeals, null, 2)); alert('Copied JSON to clipboard'); }}>Export JSON</button>
                <button style={styles.btnAlt} onClick={clearToday}>Clear</button>
              </div>
            </div>
          </div>
        )}
      </section>

      <footer style={styles.footer}>
        <div>Tip: Click the ⚙ icon to set your daily target calories.</div>
        <div style={{marginLeft:12}}>Ring color: <span style={{fontWeight:700}}>{percent}%</span></div>
      </footer>
    </div>
  );
}

// ---------- Inline styles (keeps the component standalone) ----------
const styles = {
  page: { fontFamily: 'Inter, system-ui, Arial', maxWidth:760, margin:'12px auto', padding:16, color:'#0f172a' },
  header: { display:'flex', alignItems:'center', gap:12 },
  logo: { width:44, height:44, borderRadius:12, background:'#e6fffa', display:'flex', alignItems:'center', justifyContent:'center', fontSize:22 },
  title: { margin:0, fontSize:22 },
  settings: { marginLeft:'auto', background:'#e2e8f0', border:'none', padding:8, borderRadius:8, cursor:'pointer' },
  hero: { textAlign:'center', paddingTop:8 },
  ringWrap: { display:'flex', justifyContent:'center', padding:12 },
  logSection: { marginTop:18 },
  sectionTitle: { color:'#274c4a', letterSpacing:1, marginBottom:8 },
  searchBox: { position:'relative' },
  input: { width:'100%', padding:14, borderRadius:14, border:'1px solid #e6eef0', boxShadow:'inset 0 1px 0 rgba(0,0,0,0.03)', fontSize:16 },
  sugWrap: { position:'absolute', top:56, left:0, right:0, background:'#fff', borderRadius:12, boxShadow:'0 6px 18px rgba(2,6,23,0.08)', overflow:'hidden', zIndex:20 },
  sugItem: { padding:12, display:'flex', justifyContent:'space-between', borderBottom:'1px solid #f1f5f9', cursor:'pointer' },
  addRow: { display:'flex', justifyContent:'space-between', alignItems:'center', marginTop:12 },
  qty: { width:80, padding:8, borderRadius:8, border:'1px solid #d1d5db' },
  btn: { padding:'10px 14px', borderRadius:10, background:'#10b981', color:'#fff', border:'none', cursor:'pointer' },
  btnAlt: { padding:'8px 12px', borderRadius:8, background:'#eef2ff', border:'none', cursor:'pointer' },
  smallBtn: { padding:'6px 8px', borderRadius:8, background:'#e6f3ff', border:'none', cursor:'pointer' },
  smallBtnDanger: { padding:'6px 8px', borderRadius:8, background:'#fee2e2', border:'none', cursor:'pointer' },
  mealsSection: { marginTop:22 },
  empty: { border:'2px dashed #e6f0ec', padding:28, borderRadius:12, color:'#6b7280', textAlign:'center' },
  mealList: { display:'flex', flexDirection:'column', gap:10 },
  mealItem: { display:'flex', justifyContent:'space-between', alignItems:'center', padding:12, background:'#fff', borderRadius:12, boxShadow:'0 2px 8px rgba(2,6,23,0.04)' },
  footer: { marginTop:24, display:'flex', gap:12, color:'#475569' }
};
