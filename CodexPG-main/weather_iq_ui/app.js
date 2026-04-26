const root = document.documentElement;
const form = document.querySelector("#weatherForm");
const zipPanel = document.querySelector('[data-panel="zip"]');
const cityPanel = document.querySelector('[data-panel="city"]');
const zipInput = document.querySelector("#zipInput");
const cityInput = document.querySelector("#cityInput");
const countryInput = document.querySelector("#countryInput");
const searchButton = document.querySelector(".search-button");
const locationChoices = document.querySelector("#locationChoices");
const choiceList = document.querySelector("#choiceList");
const particleLayer = document.querySelector("#particleLayer");
const locationText = document.querySelector("#locationText");
const conditionText = document.querySelector("#conditionText");
const temperatureText = document.querySelector("#temperatureText");
const feelsText = document.querySelector("#feelsText");
const humidityText = document.querySelector("#humidityText");
const windText = document.querySelector("#windText");
const updatedText = document.querySelector("#updatedText");
const timezoneText = document.querySelector("#timezoneText");
const skyPill = document.querySelector("#skyPill");
const errorText = document.querySelector("#errorText");
const personImage = document.querySelector("#personImage");
const regionText = document.querySelector("#regionText");
const outfitTitle = document.querySelector("#outfitTitle");
const outfitList = document.querySelector("#outfitList");

const particleCounts = {
  clear: 0,
  "partly-cloudy": 0,
  cloudy: 0,
  fog: 0,
  rain: 56,
  snow: 46,
  storm: 76,
  unknown: 0,
};

let currentPostalChoice = "";
let hasWeatherResult = false;
let currentWeatherSnapshot = null;

function activeMode() {
  return new FormData(form).get("mode") || "zip";
}

function activeUnit() {
  return new FormData(form).get("unit") || "fahrenheit";
}

function formatTemperature(value, unit) {
  return `${Math.round(Number(value))}\u00b0${unit}`;
}

function formatWind(value) {
  const rounded = Math.round(Number(value) * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

function celsiusToFahrenheit(value) {
  return Number(value) * 9 / 5 + 32;
}

function fahrenheitToCelsius(value) {
  return (Number(value) - 32) * 5 / 9;
}

function kmhToMph(value) {
  return Number(value) / 1.609344;
}

function mphToKmh(value) {
  return Number(value) * 1.609344;
}

function buildUnitValues(current, units) {
  const isFahrenheit = units.temperature === "F";
  const temperatureF = isFahrenheit
    ? Number(current.temperature)
    : celsiusToFahrenheit(current.temperature);
  const feelsF = isFahrenheit
    ? Number(current.apparent_temperature)
    : celsiusToFahrenheit(current.apparent_temperature);
  const windMph = units.wind_speed === "mph"
    ? Number(current.wind_speed)
    : kmhToMph(current.wind_speed);

  return {
    fahrenheit: {
      temperature: temperatureF,
      apparent_temperature: feelsF,
      wind_speed: windMph,
      temperatureUnit: "F",
      windUnit: "mph",
    },
    celsius: {
      temperature: fahrenheitToCelsius(temperatureF),
      apparent_temperature: fahrenheitToCelsius(feelsF),
      wind_speed: mphToKmh(windMph),
      temperatureUnit: "C",
      windUnit: "km/h",
    },
  };
}

function formatLocation(location) {
  const admin = location.admin ? `, ${location.admin}` : "";
  return `${location.name}${admin}, ${location.country}`;
}

function formatObservedTime(value) {
  if (!value) {
    return "Updated just now";
  }

  const match = String(value).match(/T(\d{2}):(\d{2})/);
  if (!match) {
    return "Updated just now";
  }

  const hour = Number(match[1]);
  const minute = match[2];
  const period = hour >= 12 ? "PM" : "AM";
  const displayHour = hour % 12 || 12;
  return `Updated ${displayHour}:${minute} ${period}`;
}

function setLoading(isLoading) {
  searchButton.disabled = isLoading;
  searchButton.classList.toggle("is-loading", isLoading);
  if (isLoading) {
    updatedText.textContent = "Reading the sky...";
    errorText.textContent = "";
  }
}

function clearLocationChoices() {
  locationChoices.hidden = true;
  choiceList.textContent = "";
}

function syncModePanels() {
  const mode = activeMode();
  zipPanel.classList.toggle("is-hidden", mode !== "zip");
  cityPanel.classList.toggle("is-hidden", mode !== "city");
  zipInput.toggleAttribute("required", mode === "zip");
  cityInput.toggleAttribute("required", mode === "city");
  countryInput.toggleAttribute("required", mode === "city");
}

function setParticles(kind, intensity) {
  particleLayer.textContent = "";
  const count = particleCounts[kind] || 0;
  const isSnow = kind === "snow";

  for (let index = 0; index < count; index += 1) {
    const particle = document.createElement("i");
    particle.className = isSnow ? "flake" : "drop";
    particle.style.left = `${Math.random() * 100}%`;
    particle.style.animationDelay = `${Math.random() * -7}s`;
    particle.style.opacity = `${0.26 + Math.random() * 0.64}`;

    if (isSnow) {
      particle.style.animationDuration = `${5 + Math.random() * 7}s`;
      particle.style.setProperty("--drift", `${Math.random() * 120 - 60}px`);
      particle.style.width = `${4 + Math.random() * 7}px`;
      particle.style.height = particle.style.width;
    } else {
      particle.style.animationDuration = `${0.55 + Math.random() * 0.85}s`;
      particle.style.height = intensity === "heavy" ? `${26 + Math.random() * 20}px` : `${15 + Math.random() * 13}px`;
    }

    particleLayer.append(particle);
  }
}

function setOutfit(style) {
  root.dataset.outfit = style.outfit;
  personImage.setAttribute(
    "aria-label",
    `Human dressed in ${style.headline.toLowerCase()} for ${style.region}.`,
  );
  regionText.textContent = style.region;
  outfitTitle.textContent = style.headline;
  outfitList.textContent = "";

  style.items.forEach((item) => {
    const element = document.createElement("li");
    element.textContent = item;
    outfitList.append(element);
  });
}

function applyWeather(payload) {
  currentWeatherSnapshot = {
    ...payload,
    unitValues: buildUnitValues(payload.current, payload.units),
  };
  renderWeather(activeUnit());
}

function renderWeather(unit) {
  if (!currentWeatherSnapshot) {
    return;
  }

  const { visual, current, location, style, unitValues } = currentWeatherSnapshot;
  const values = unitValues[unit] || unitValues.fahrenheit;
  root.dataset.weather = visual.kind;
  root.dataset.intensity = visual.intensity;
  root.dataset.sky = visual.sky;
  setParticles(visual.kind, visual.intensity);
  setOutfit(style);

  locationText.textContent = formatLocation(location);
  conditionText.textContent = current.condition;
  temperatureText.textContent = formatTemperature(values.temperature, values.temperatureUnit);
  feelsText.textContent = formatTemperature(
    values.apparent_temperature,
    values.temperatureUnit,
  );
  humidityText.textContent = `${current.humidity}%`;
  windText.textContent = `${formatWind(values.wind_speed)} ${values.windUnit}`;
  updatedText.textContent = formatObservedTime(current.observed_at);
  timezoneText.textContent = currentWeatherSnapshot.timezone || "Local time";
  skyPill.textContent = current.is_day ? "Sun visible" : "Moon visible";
  errorText.textContent = "";
  currentPostalChoice = location.mode === "zip" ? location.id || "" : "";
  hasWeatherResult = true;
  clearLocationChoices();
}

function showLocationChoices(payload) {
  choiceList.textContent = "";
  locationChoices.hidden = false;
  locationText.textContent = `Postal code ${payload.postal_code}`;
  conditionText.textContent = "Select a city";
  temperatureText.textContent = "--";
  updatedText.textContent = `${payload.choices.length} matches found`;
  timezoneText.textContent = "Choose location";
  errorText.textContent = "";
  currentPostalChoice = "";
  hasWeatherResult = false;
  currentWeatherSnapshot = null;

  payload.choices.forEach((choice) => {
    const button = document.createElement("button");
    const admin = choice.admin ? `${choice.admin}, ` : "";
    button.type = "button";
    button.className = "choice-button";
    button.dataset.choice = choice.id;
    const name = document.createElement("strong");
    const area = document.createElement("span");
    name.textContent = choice.name;
    area.textContent = `${admin}${choice.country}`;
    button.append(name, area);
    choiceList.append(button);
  });
}

function buildRequestUrl(choiceId = "") {
  const data = new FormData(form);
  const params = new URLSearchParams();
  const mode = String(data.get("mode") || "zip");
  params.set("mode", mode);
  params.set("unit", String(data.get("unit") || "fahrenheit"));

  if (mode === "zip") {
    const zip = String(data.get("zip") || "").trim();
    if (!/^\d{5,6}$/.test(zip)) {
      throw new Error("Enter a 5 or 6 digit postal code.");
    }
    params.set("zip", zip);
    if (choiceId) {
      params.set("choice", choiceId);
    }
  } else {
    const city = String(data.get("city") || "").trim();
    const country = String(data.get("country") || "").trim();
    if (!city || !country) {
      throw new Error("Enter both city and country.");
    }
    params.set("city", city);
    params.set("country", country);
  }

  return `/api/weatheriq?${params.toString()}`;
}

async function fetchWeather(choiceId = "") {
  try {
    const url = buildRequestUrl(choiceId);
    setLoading(true);
    const response = await fetch(url);
    const payload = await response.json();

    if (!response.ok) {
      throw new Error(payload.error || "WeatherIQ could not find that forecast.");
    }

    if (payload.needs_selection) {
      showLocationChoices(payload);
      savePreferences();
      return;
    }

    applyWeather(payload);
    savePreferences();
  } catch (error) {
    errorText.textContent = error.message;
    updatedText.textContent = "Weather unavailable";
    hasWeatherResult = false;
    currentWeatherSnapshot = null;
  } finally {
    setLoading(false);
  }
}

function savePreferences() {
  const data = Object.fromEntries(new FormData(form).entries());
  localStorage.setItem("weatheriq:preferences", JSON.stringify(data));
}

function restorePreferences() {
  const raw = localStorage.getItem("weatheriq:preferences");
  if (!raw) {
    return;
  }

  try {
    const data = JSON.parse(raw);
    Object.entries(data).forEach(([key, value]) => {
      const field = form.elements[key];
      if (!field) {
        return;
      }

      if (field instanceof RadioNodeList) {
        const input = form.querySelector(`input[name="${key}"][value="${value}"]`);
        if (input) {
          input.checked = true;
        }
      } else {
        field.value = value;
      }
    });
  } catch {
    localStorage.removeItem("weatheriq:preferences");
  }
}

form.addEventListener("change", (event) => {
  syncModePanels();

  if (event.target.name === "mode") {
    clearLocationChoices();
    return;
  }

  if (event.target.name === "unit" && hasWeatherResult) {
    renderWeather(activeUnit());
    savePreferences();
  }
});
form.addEventListener("submit", (event) => {
  event.preventDefault();
  clearLocationChoices();
  currentPostalChoice = "";
  fetchWeather();
});
choiceList.addEventListener("click", (event) => {
  const button = event.target.closest(".choice-button");
  if (!button) {
    return;
  }

  currentPostalChoice = button.dataset.choice;
  fetchWeather(currentPostalChoice);
});

restorePreferences();
syncModePanels();
form.requestSubmit();
