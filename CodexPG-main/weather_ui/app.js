const form = document.querySelector("#weatherForm");
const zipInput = document.querySelector("#zipInput");
const particleLayer = document.querySelector("#particleLayer");
const locationName = document.querySelector("#locationName");
const conditionText = document.querySelector("#conditionText");
const temperatureText = document.querySelector("#temperatureText");
const feelsText = document.querySelector("#feelsText");
const humidityText = document.querySelector("#humidityText");
const windText = document.querySelector("#windText");
const updatedText = document.querySelector("#updatedText");
const zipText = document.querySelector("#zipText");
const errorText = document.querySelector("#errorText");
const searchButton = document.querySelector(".search-button");

const particleCounts = {
  clear: 0,
  "partly-cloudy": 0,
  cloudy: 0,
  fog: 0,
  rain: 52,
  snow: 42,
  storm: 68,
  unknown: 0,
};

let hasWeatherResult = false;
let currentWeatherSnapshot = null;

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

function formatObservedTime(value) {
  if (!value) {
    return "Updated just now";
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Updated just now";
  }

  return `Updated ${date.toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit",
  })}`;
}

function setLoading(isLoading) {
  searchButton.disabled = isLoading;
  searchButton.classList.toggle("is-loading", isLoading);
  updatedText.textContent = isLoading ? "Checking sky..." : updatedText.textContent;
}

function setParticles(kind, intensity) {
  particleLayer.textContent = "";
  const count = particleCounts[kind] || 0;
  const particleClass = kind === "snow" ? "flake" : "drop";

  for (let index = 0; index < count; index += 1) {
    const particle = document.createElement("i");
    particle.className = particleClass;
    particle.style.left = `${Math.random() * 100}%`;
    particle.style.animationDelay = `${Math.random() * -7}s`;
    particle.style.animationDuration = `${0.65 + Math.random() * (kind === "snow" ? 8 : 0.9)}s`;
    particle.style.opacity = `${0.3 + Math.random() * 0.6}`;

    if (kind === "snow") {
      particle.style.setProperty("--drift", `${Math.random() * 90 - 45}px`);
      particle.style.width = `${4 + Math.random() * 6}px`;
      particle.style.height = particle.style.width;
    } else {
      particle.style.height = intensity === "heavy" ? `${22 + Math.random() * 18}px` : `${14 + Math.random() * 12}px`;
    }

    particleLayer.append(particle);
  }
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

  const { visual, current, location, unitValues } = currentWeatherSnapshot;
  const kind = visual.kind;
  const intensity = visual.intensity;
  const values = unitValues[unit] || unitValues.fahrenheit;
  document.documentElement.dataset.weather = kind;
  document.documentElement.dataset.intensity = intensity;
  setParticles(kind, intensity);

  locationName.textContent = `${location.city}, ${location.state}`;
  conditionText.textContent = current.condition;
  temperatureText.textContent = formatTemperature(values.temperature, values.temperatureUnit);
  feelsText.textContent = formatTemperature(
    values.apparent_temperature,
    values.temperatureUnit,
  );
  humidityText.textContent = `${current.humidity}%`;
  windText.textContent = `${formatWind(values.wind_speed)} ${values.windUnit}`;
  updatedText.textContent = formatObservedTime(current.observed_at);
  zipText.textContent = `ZIP ${location.zip}`;
  errorText.textContent = "";
  hasWeatherResult = true;
}

async function fetchWeather(zipCode, unit) {
  setLoading(true);

  try {
    const response = await fetch(`/api/weather?zip=${encodeURIComponent(zipCode)}&unit=${unit}`);
    const payload = await response.json();

    if (!response.ok) {
      throw new Error(payload.error || "Unable to fetch weather.");
    }

    applyWeather(payload);
    localStorage.setItem("zipcast:lastZip", zipCode);
    localStorage.setItem("zipcast:unit", unit);
  } catch (error) {
    errorText.textContent = error.message;
    updatedText.textContent = "Weather unavailable";
    hasWeatherResult = false;
    currentWeatherSnapshot = null;
  } finally {
    setLoading(false);
  }
}

function restoreSavedPreferences() {
  const savedZip = localStorage.getItem("zipcast:lastZip");
  const savedUnit = localStorage.getItem("zipcast:unit");

  if (savedZip) {
    zipInput.value = savedZip;
    zipText.textContent = `ZIP ${savedZip}`;
  }

  if (savedUnit) {
    const unitInput = form.querySelector(`input[name="unit"][value="${savedUnit}"]`);
    if (unitInput) {
      unitInput.checked = true;
    }
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const zipCode = String(data.get("zip") || "").trim();
  const unit = String(data.get("unit") || "fahrenheit");

  if (!/^\d{5}$/.test(zipCode)) {
    errorText.textContent = "Enter a 5-digit ZIP code.";
    zipInput.focus();
    return;
  }

  fetchWeather(zipCode, unit);
});
form.addEventListener("change", (event) => {
  if (event.target.name !== "unit" || !hasWeatherResult) {
    return;
  }

  renderWeather(activeUnit());
  localStorage.setItem("zipcast:unit", activeUnit());
});

restoreSavedPreferences();
form.requestSubmit();
