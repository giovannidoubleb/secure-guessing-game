// Offline demo data so the app is fully usable before a backend/API key is set up.
(function () {
  const R = (title, emoji, timeMinutes, difficulty, uses, ingredients, steps) => ({ title, emoji, timeMinutes, difficulty, uses, ingredients, steps });

  const ITEMS = {
    avocado: {
      name: "Avocado", emoji: "🥑", category: "Fruit", confidence: 0.96,
      nutrition: { basis: "per 100 g", calories: 160, protein_g: 2, carbs_g: 8.5, fat_g: 14.7, fiber_g: 6.7, sugar_g: 0.7 },
      micronutrients: [
        { name: "Vitamin K", amount: "21 µg", dvPercent: 18 }, { name: "Folate", amount: "81 µg", dvPercent: 20 },
        { name: "Potassium", amount: "485 mg", dvPercent: 10 }, { name: "Vitamin E", amount: "2.1 mg", dvPercent: 14 },
        { name: "Vitamin C", amount: "10 mg", dvPercent: 11 },
      ],
      shelfLife: { daysLeft: 2, storage: "counter", condition: "Dark skin with slight give – ripe now.", signsOfSpoilage: ["Very soft or caved-in spots", "Brown or stringy flesh", "Sour or chemical smell"], tip: "Ripe already? Move it to the fridge to buy yourself 2–3 extra days." },
    },
    strawberries: {
      name: "Strawberries", emoji: "🍓", category: "Fruit", confidence: 0.94,
      nutrition: { basis: "per 100 g", calories: 32, protein_g: 0.7, carbs_g: 7.7, fat_g: 0.3, fiber_g: 2, sugar_g: 4.9 },
      micronutrients: [
        { name: "Vitamin C", amount: "59 mg", dvPercent: 65 }, { name: "Manganese", amount: "0.39 mg", dvPercent: 17 },
        { name: "Folate", amount: "24 µg", dvPercent: 6 }, { name: "Potassium", amount: "153 mg", dvPercent: 3 },
      ],
      shelfLife: { daysLeft: 3, storage: "fridge", condition: "Bright red, a couple of soft berries.", signsOfSpoilage: ["White or grey fuzzy mould", "Mushy, leaking berries", "Fermented smell"], tip: "Don't wash until you eat them, and pull out any soft ones so mould can't spread." },
    },
    spinach: {
      name: "Baby spinach", emoji: "🥬", category: "Vegetable", confidence: 0.9,
      nutrition: { basis: "per 100 g", calories: 23, protein_g: 2.9, carbs_g: 3.6, fat_g: 0.4, fiber_g: 2.2, sugar_g: 0.4 },
      micronutrients: [
        { name: "Vitamin K", amount: "483 µg", dvPercent: 402 }, { name: "Vitamin A", amount: "469 µg", dvPercent: 52 },
        { name: "Folate", amount: "194 µg", dvPercent: 49 }, { name: "Iron", amount: "2.7 mg", dvPercent: 15 },
        { name: "Magnesium", amount: "79 mg", dvPercent: 19 },
      ],
      shelfLife: { daysLeft: 4, storage: "fridge", condition: "Leaves look crisp; a few wilted at the edges.", signsOfSpoilage: ["Slimy dark leaves", "Strong sulphur smell", "Liquid pooling in the bag"], tip: "Tuck a dry paper towel in the bag to soak up moisture – it stays crisp much longer." },
    },
    banana: {
      name: "Bananas", emoji: "🍌", category: "Fruit", confidence: 0.97,
      nutrition: { basis: "per medium banana", calories: 105, protein_g: 1.3, carbs_g: 27, fat_g: 0.4, fiber_g: 3.1, sugar_g: 14.4 },
      micronutrients: [
        { name: "Vitamin B6", amount: "0.4 mg", dvPercent: 25 }, { name: "Vitamin C", amount: "10 mg", dvPercent: 11 },
        { name: "Potassium", amount: "422 mg", dvPercent: 9 }, { name: "Manganese", amount: "0.3 mg", dvPercent: 13 },
      ],
      shelfLife: { daysLeft: 3, storage: "counter", condition: "Yellow with brown freckles – peak sweetness.", signsOfSpoilage: ["Black, leaking skin", "Fruit flies", "Mushy grey flesh"], tip: "Spotty bananas are perfect for baking. Peel and freeze them for smoothies." },
    },
    milk: {
      name: "Milk", emoji: "🥛", category: "Dairy", confidence: 0.88,
      nutrition: { basis: "per 250 ml glass", calories: 122, protein_g: 8.1, carbs_g: 11.7, fat_g: 4.8, fiber_g: 0, sugar_g: 12.3 },
      micronutrients: [
        { name: "Calcium", amount: "293 mg", dvPercent: 23 }, { name: "Vitamin B12", amount: "1.2 µg", dvPercent: 50 },
        { name: "Vitamin D", amount: "2.9 µg", dvPercent: 15 }, { name: "Riboflavin", amount: "0.45 mg", dvPercent: 35 },
      ],
      shelfLife: { daysLeft: 5, storage: "fridge", condition: "Sealed carton; assuming a recent purchase.", signsOfSpoilage: ["Sour smell", "Lumpy texture", "Yellowish tint"], tip: "Keep it on a shelf, not in the door – the door is the warmest part of the fridge." },
    },
  };

  const RECIPES = [
    R("Smashed avocado & strawberry toast", "🥑", 10, "easy", ["Avocado", "Strawberries"],
      ["1 ripe avocado", "4 strawberries, sliced", "2 slices sourdough", "Lemon juice, salt, chilli flakes", "Drizzle of honey"],
      ["Toast the bread until deeply golden.", "Mash avocado with lemon, salt and chilli.", "Spread thickly on the toast.", "Top with strawberries and a little honey."]),
    R("Green power smoothie", "🥤", 5, "easy", ["Baby spinach", "Bananas", "Milk"],
      ["2 handfuls spinach", "1 banana (frozen is best)", "250 ml milk", "1 tbsp oats", "Ice"],
      ["Add milk and spinach to the blender first.", "Blend until totally smooth.", "Add banana, oats and ice.", "Blend again and drink straight away."]),
    R("Creamy spinach & avocado pasta", "🍝", 20, "easy", ["Avocado", "Baby spinach"],
      ["200 g pasta", "1 avocado", "2 handfuls spinach", "1 garlic clove", "Lemon, parmesan, olive oil"],
      ["Cook the pasta; save a mug of pasta water.", "Blend avocado, half the spinach, garlic, lemon and oil.", "Toss pasta with the sauce and a splash of water.", "Stir through remaining spinach and top with parmesan."]),
    R("Banana-berry baked oats", "🍌", 30, "easy", ["Bananas", "Strawberries", "Milk"],
      ["2 spotty bananas", "Handful strawberries", "120 g oats", "250 ml milk", "1 egg, 1 tsp baking powder, cinnamon"],
      ["Heat oven to 190°C / 375°F.", "Mash bananas, whisk in milk and egg.", "Stir in oats, baking powder and cinnamon.", "Pour into a dish, top with berries.", "Bake 25 minutes until golden."]),
  ];

  const SCENES = [["avocado", "strawberries"], ["spinach", "banana"], ["avocado"], ["banana", "milk"], ["strawberries", "spinach"]];

  function clone(x) { return JSON.parse(JSON.stringify(x)); }

  window.RipeDemo = {
    item(key) { return clone(ITEMS[key]); },
    scan() {
      const scene = SCENES[Math.floor(Math.random() * SCENES.length)];
      const items = scene.map((k) => clone(ITEMS[k]));
      const names = new Set(items.map((i) => i.name));
      const recipes = RECIPES.filter((r) => r.uses.some((u) => names.has(u))).slice(0, 3);
      return { items, recipes: clone(recipes.length ? recipes : RECIPES.slice(0, 3)) };
    },
    recipes(pantry) {
      const names = new Set((pantry || []).map((p) => p.name));
      const ranked = RECIPES.slice().sort((a, b) => b.uses.filter((u) => names.has(u)).length - a.uses.filter((u) => names.has(u)).length);
      return { recipes: clone(ranked) };
    },
    assistant(message, pantry) {
      const m = message.toLowerCase();
      const soon = (pantry || []).slice().sort((a, b) => a.daysLeft - b.daysLeft);
      if (/(off|expir|spoil|first|soon|use up)/.test(m)) {
        if (!soon.length) return "Your pantry's empty right now. Scan a few things and I'll keep an eye on them for you.";
        const top = soon.slice(0, 2).map((p) => `${p.name.toLowerCase()} with ${p.daysLeft <= 0 ? "no days" : p.daysLeft + (p.daysLeft === 1 ? " day" : " days")} left`);
        return `Your ${top.join(" and your ")} should go first. Want a quick recipe that uses ${soon.length > 1 ? "both" : "it"}?`;
      }
      if (/(dinner|recipe|cook|make|eat|hungry|lunch|breakfast)/.test(m)) {
        const r = soon.length ? this.recipes(pantry).recipes[0] : RECIPES[2];
        return `How about ${r.title.toLowerCase()}? It takes about ${r.timeMinutes} minutes and uses up ${r.uses.slice(0, 2).join(" and ").toLowerCase()}.`;
      }
      if (/avocado/.test(m)) return "Avocado is great for you: loads of fibre, healthy fats and potassium. It's calorie-dense, so half a fruit is a good portion.";
      if (/(protein)/.test(m)) return "Eggs, Greek yoghurt, lentils and chicken are easy protein wins. Aim for some with every meal.";
      if (/(hi|hello|hey)/.test(m)) return "Hey! I'm Ripe. Ask me what's going off, or what to cook tonight.";
      return "Good question! I'm in demo mode right now, so connect the AI backend and I can answer anything about your food.";
    },
  };
})();
