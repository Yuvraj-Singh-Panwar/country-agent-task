import React, { useState } from 'react';
import './index.css';

// Helper for formatting large numbers
const formatNumber = (num) => {
  if (!num) return 'N/A';
  return new Intl.NumberFormat().format(num);
};

function App() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setError(null); 
    setResult(null);

    try {
      const response = await fetch('http://localhost:8000/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: query.trim() }),
      });

      if (!response.ok) {
        throw new Error(`Server responded with ${response.status}`);
      }

      const data = await response.json();
      
      if (data.error) {
        throw new Error(data.error);
      }

      setResult(data);
    } catch (err) {
      setError(err.message || 'An error occurred while fetching information.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-container">
      <header className="header">
        <h1>Country Intelligence</h1>
        <p>Ask anything about any country in the world.</p>
      </header>

      <form className="search-container" onSubmit={handleSearch}>
        <input
          type="text"
          className="search-input"
          placeholder="e.g. What is the population of Germany?"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={loading}
        />
        <button type="submit" className="search-btn" disabled={loading || !query.trim()}>
          {loading ? 'Searching...' : 'Search'}
        </button>
      </form>

      {error && (
        <div className="error-msg">
          <p>{error}</p>
        </div>
      )}

      {loading && (
        <div className="loading-container">
          <div className="orb"></div>
          <div className="orb"></div>
          <div className="orb"></div>
        </div>
      )}

      {result && result.country_data && !loading && !error && (
        <main className="result-card">
          <div className="card-header">
            <div className="names-wrapper">
              <h2>{result.country_data.name?.common || result.country}</h2>
              <p>{result.country_data.name?.official}</p>
            </div>
            <div className="flag">
              {result.country_data.cca2 ? 
                String.fromCodePoint(
                  ...result.country_data.cca2.toUpperCase().split('').map(c => 127397 + c.charCodeAt(0))
                ) : '🌍'
              }
            </div>
          </div>

          <div className="ai-answer">
            {result.answer}
          </div>

          <div className="data-grid">
            <div className="data-item">
              <span className="item-label">Capital</span>
              <span className="item-value">{result.country_data.capital?.join(', ') || 'N/A'}</span>
            </div>
            <div className="data-item">
              <span className="item-label">Population</span>
              <span className="item-value">{formatNumber(result.country_data.population)}</span>
            </div>
            <div className="data-item">
              <span className="item-label">Region</span>
              <span className="item-value">
                {[result.country_data.region, result.country_data.subregion]
                  .filter(Boolean).join(' / ') || 'N/A'}
              </span>
            </div>
            <div className="data-item">
              <span className="item-label">Area (km²)</span>
              <span className="item-value">{formatNumber(result.country_data.area)}</span>
            </div>
            <div className="data-item">
              <span className="item-label">Currency</span>
              <span className="item-value">
                {result.country_data.currencies 
                  ? Object.entries(result.country_data.currencies).map(([code, c]) => `${c.name} (${code})`).join(', ') 
                  : 'N/A'
                }
              </span>
            </div>
            <div className="data-item">
              <span className="item-label">Languages</span>
              <span className="item-value">
                {result.country_data.languages 
                  ? Object.values(result.country_data.languages).slice(0, 3).join(', ') 
                  : 'N/A'
                }
              </span>
            </div>
          </div>
        </main>
      )}

      {/* Fallback if no country_data but we have an answer */}
      {result && !result.country_data && !loading && !error && (
        <main className="result-card">
          <div className="ai-answer">
            {result.answer}
          </div>
        </main>
      )}

    </div>
  );
}

export default App;
