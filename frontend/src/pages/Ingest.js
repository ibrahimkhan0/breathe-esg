import React, { useState, useRef } from 'react';
import api from '../api';

const SOURCES = [
  {
    key: 'sap_fuel_procurement',
    label: 'SAP Fuel & Procurement',
    scope: 'Scope 1 & 3',
    scopeColor: 'var(--scope1)',
    description: 'SAP flat-file IDoc/BSEG extract. Tab-delimited, supports German column headers (Werk, Kostenstelle, Menge), European decimal format (1.234,56), DD.MM.YYYY dates, plant codes.',
    columns: 'Belegnummer, Buchungsdatum, Werk, Kostenstelle, Materialbeschreibung, Menge, Mengeneinheit, Wert, Wahrung, Lieferant',
    icon: '⚙️',
  },
  {
    key: 'utility_electricity',
    label: 'Utility Electricity',
    scope: 'Scope 2',
    scopeColor: 'var(--scope2)',
    description: 'CSV portal export from utility providers. Handles billing periods that don\'t align with calendar months. Applies grid emission factors by country (India default: 0.708 kgCO₂e/kWh, CEA 2023).',
    columns: 'Meter ID, Location, Billing Period Start, Billing Period End, kWh, Tariff, Country, Cost, Currency',
    icon: '⚡',
  },
  {
    key: 'corporate_travel',
    label: 'Corporate Travel',
    scope: 'Scope 3',
    scopeColor: 'var(--scope3)',
    description: 'Concur/Navan-style CSV export. Handles flights (derives distance from IATA airport codes when not provided), hotels (nightly EF), ground transport. Applies cabin class multipliers (economy 1×, business 2.9×).',
    columns: 'Trip ID, Traveler, Travel Type, Origin, Destination, Travel Date, Return Date, Cabin Class, Distance (km), Hotel Name, Nights, Amount, Currency, Cost Center',
    icon: '✈️',
  },
];

function UploadCard({ source, onIngested }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [downloading, setDownloading] = useState(false);
  const fileRef = useRef();

  const downloadSample = async () => {
    setDownloading(true);
    const r = await api.get(`/sample-data/?source_type=${source.key}`);
    const blob = new Blob([r.data.csv_content], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = r.data.filename; a.click();
    URL.revokeObjectURL(url);
    setDownloading(false);
  };

  const upload = async () => {
    if (!file) return;
    setLoading(true); setError(''); setResult(null);
    const fd = new FormData();
    fd.append('file', file);
    fd.append('source_type', source.key);
    try {
      const r = await api.post('/ingest/', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      setResult(r.data);
      onIngested?.();
    } catch (e) {
      setError(e.response?.data?.error || 'Upload failed');
    } finally { setLoading(false); }
  };

  return (
    <div className="card" style={{ marginBottom: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
          <span style={{ fontSize: 28 }}>{source.icon}</span>
          <div>
            <div style={{ fontFamily: 'var(--font-head)', fontWeight: 600, fontSize: 15, marginBottom: 2 }}>
              {source.label}
            </div>
            <span className={`badge badge-scope${source.scope.includes('1') ? '1' : source.scope.includes('2') ? '2' : '3'}`} style={{ fontSize: 10 }}>
              {source.scope}
            </span>
          </div>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={downloadSample} disabled={downloading}>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          {downloading ? 'Downloading…' : 'Sample CSV'}
        </button>
      </div>

      <p style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 12, lineHeight: 1.6 }}>
        {source.description}
      </p>
      <div style={{ background: 'var(--bg)', borderRadius: 6, padding: '8px 12px', marginBottom: 16, fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-dim)', lineHeight: 1.8 }}>
        Expected columns: {source.columns}
      </div>

      {/* Drop zone */}
      <div
        onClick={() => fileRef.current?.click()}
        onDragOver={e => { e.preventDefault(); }}
        onDrop={e => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) setFile(f); }}
        style={{
          border: `1.5px dashed ${file ? 'var(--accent)' : 'var(--border)'}`,
          borderRadius: 8,
          padding: '20px',
          textAlign: 'center',
          cursor: 'pointer',
          background: file ? 'var(--accent-dim)' : 'var(--bg)',
          transition: 'all 0.2s',
          marginBottom: 14,
        }}
      >
        <input ref={fileRef} type="file" accept=".csv,.txt,.tsv" style={{ display: 'none' }}
          onChange={e => setFile(e.target.files[0])} />
        {file ? (
          <div>
            <div style={{ color: 'var(--accent)', fontWeight: 500, fontSize: 13 }}>{file.name}</div>
            <div style={{ color: 'var(--text-muted)', fontSize: 11, marginTop: 3 }}>
              {(file.size / 1024).toFixed(1)} KB · Click to change
            </div>
          </div>
        ) : (
          <div>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--text-dim)" strokeWidth="1.5" style={{ marginBottom: 8 }}>
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
            </svg>
            <div style={{ fontSize: 13, color: 'var(--text-muted)' }}>Drop CSV here or <span style={{ color: 'var(--accent)' }}>browse</span></div>
          </div>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {result && (
        <div className="alert alert-success">
          ✓ Ingested <strong>{result.rows_ingested}</strong> records into batch {result.batch_id.slice(0,8)}…
          {result.errors?.length > 0 && (
            <details style={{ marginTop: 8 }}>
              <summary style={{ cursor: 'pointer', fontSize: 12 }}>{result.errors.length} parse errors</summary>
              <div style={{ marginTop: 6, fontFamily: 'var(--font-mono)', fontSize: 11, lineHeight: 1.8 }}>
                {result.errors.slice(0, 5).map((e, i) => (
                  <div key={i}>Row {e.row}: {e.error}</div>
                ))}
              </div>
            </details>
          )}
        </div>
      )}

      <button className="btn btn-primary" onClick={upload} disabled={!file || loading} style={{ width: '100%', justifyContent: 'center' }}>
        {loading ? <><div className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }}/> Processing…</> : 'Ingest File'}
      </button>
    </div>
  );
}

export default function Ingest() {
  return (
    <div>
      <div className="page-header">
        <div className="page-title">Ingest Data</div>
        <div className="page-subtitle">Upload files from SAP, utility portals, or corporate travel platforms</div>
      </div>
      <div style={{ maxWidth: 720 }}>
        {SOURCES.map(s => <UploadCard key={s.key} source={s} />)}
      </div>
    </div>
  );
}
