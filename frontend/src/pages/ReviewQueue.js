import React, { useState, useEffect, useCallback } from 'react';
import api from '../api';

function StatusBadge({ status }) {
  return <span className={`badge badge-${status}`}>{status}</span>;
}

function ScopeBadge({ scope }) {
  return <span className={`badge badge-scope${scope}`}>Scope {scope}</span>;
}

function Modal({ record, onClose, onAction }) {
  const [note, setNote] = useState('');
  const [loading, setLoading] = useState(false);

  const act = async (action) => {
    setLoading(true);
    try {
      const payload = { note };
      if (action === 'flag') payload.reason = note || 'Flagged by analyst';
      await api.post(`/records/${record.id}/${action}/`, payload);
      onAction(record.id, action);
      onClose();
    } finally { setLoading(false); }
  };

  const raw = record.source_raw_json || {};
  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal" style={{ width: 580, maxHeight: '85vh', overflowY: 'auto' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 18 }}>
          <div>
            <div className="modal-title" style={{ marginBottom: 4 }}>{record.activity_description}</div>
            <div style={{ display: 'flex', gap: 6 }}>
              <ScopeBadge scope={record.scope}/>
              <StatusBadge status={record.status}/>
            </div>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={onClose}>✕</button>
        </div>

        {record.flag_reason && (
          <div className="alert alert-warn" style={{ marginBottom: 14 }}>
            <strong>Auto-flag:</strong> {record.flag_reason}
          </div>
        )}

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px 16px', marginBottom: 16 }}>
          {[
            ['Date', record.activity_date],
            ['Category', record.category_display || record.category],
            ['Raw quantity', `${record.raw_quantity} ${record.raw_unit}`],
            ['Normalized', `${record.normalized_quantity} ${record.normalized_unit}`],
            ['Emission factor', record.emission_factor ? `${record.emission_factor} kgCO₂e/${record.normalized_unit}` : '—'],
            ['CO₂e', record.co2e_kg ? `${parseFloat(record.co2e_kg).toFixed(2)} kg` : '—'],
            ['Plant/Location', record.source_plant_code || record.source_location || '—'],
            ['Vendor/Traveler', record.source_vendor || '—'],
            ['Cost centre', record.source_cost_center || '—'],
            ['EF Source', record.emission_factor_source || '—'],
            ['Row ID', record.source_row_id || '—'],
            ['Manually edited', record.is_manually_edited ? 'Yes' : 'No'],
          ].map(([k, v]) => (
            <div key={k}>
              <div style={{ fontSize: 10, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.6px', fontWeight: 500 }}>{k}</div>
              <div style={{ fontSize: 13, color: 'var(--text)', marginTop: 2 }}>{v}</div>
            </div>
          ))}
        </div>

        {Object.keys(raw).length > 0 && (
          <details style={{ marginBottom: 14 }}>
            <summary style={{ cursor: 'pointer', fontSize: 12, color: 'var(--text-muted)', padding: '6px 0' }}>
              View raw source data ({Object.keys(raw).length} fields)
            </summary>
            <div style={{
              background: 'var(--bg)', borderRadius: 6, padding: '10px 12px', marginTop: 8,
              fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-muted)',
              lineHeight: 1.8, maxHeight: 160, overflowY: 'auto',
            }}>
              {Object.entries(raw).map(([k, v]) => (
                <div key={k}><span style={{ color: 'var(--accent)', opacity: 0.7 }}>{k}</span>: {String(v)}</div>
              ))}
            </div>
          </details>
        )}

        {record.analyst_note && (
          <div style={{ marginBottom: 12, padding: '10px 12px', background: 'var(--bg)', borderRadius: 6, fontSize: 13, color: 'var(--text-muted)' }}>
            <strong style={{ color: 'var(--text)' }}>Note:</strong> {record.analyst_note}
          </div>
        )}

        <div style={{ marginBottom: 14 }}>
          <label style={{ display: 'block', fontSize: 12, color: 'var(--text-muted)', marginBottom: 6, fontWeight: 500 }}>
            Analyst note (optional)
          </label>
          <textarea className="filter-input" value={note} onChange={e => setNote(e.target.value)}
            placeholder="Add context for auditors…" style={{ width: '100%', minHeight: 70, resize: 'vertical' }}/>
        </div>

        <div className="modal-actions">
          <button className="btn btn-ghost btn-sm" onClick={() => act('flag')} disabled={loading}>🚩 Flag</button>
          <button className="btn btn-danger btn-sm" onClick={() => act('reject')} disabled={loading}>Reject</button>
          <button className="btn btn-primary btn-sm" onClick={() => act('approve')} disabled={loading}>
            {loading ? 'Saving…' : '✓ Approve'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ReviewQueue() {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ scope: '', status: 'pending', source_type: '', search: '' });
  const [selected, setSelected] = useState(null);
  const [bulkIds, setBulkIds] = useState(new Set());
  const [bulking, setBulking] = useState(false);
  const [total, setTotal] = useState(0);

  const fetchRecords = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => { if (v) params.set(k, v); });
    const r = await api.get(`/records/?${params}`);
    const data = Array.isArray(r.data) ? r.data : (r.data.results || []);
    setRecords(data);
    setTotal(Array.isArray(r.data) ? data.length : (r.data.count || data.length));
    setLoading(false);
  }, [filters]);

  useEffect(() => { fetchRecords(); }, [fetchRecords]);

  const handleAction = (id, action) => {
    setRecords(prev => prev.map(r =>
      r.id === id ? { ...r, status: action === 'flag' ? 'flagged' : action === 'approve' ? 'approved' : action } : r
    ));
  };

  const bulkApprove = async () => {
    setBulking(true);
    await api.post('/records/bulk_approve/', { ids: [...bulkIds] });
    setBulkIds(new Set());
    fetchRecords();
    setBulking(false);
  };

  const toggleBulk = (id) => {
    setBulkIds(prev => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const toggleAllBulk = () => {
    const pendingIds = records.filter(r => r.status === 'pending').map(r => r.id);
    if (bulkIds.size === pendingIds.length) {
      setBulkIds(new Set());
    } else {
      setBulkIds(new Set(pendingIds));
    }
  };

  const setFilter = (k, v) => setFilters(p => ({ ...p, [k]: v }));

  const scopeColors = { '1': 'var(--scope1)', '2': 'var(--scope2)', '3': 'var(--scope3)' };

  return (
    <div>
      <div className="page-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <div className="page-title">Review Queue</div>
          <div className="page-subtitle">{total} records · Click any row to review</div>
        </div>
        {bulkIds.size > 0 && (
          <button className="btn btn-primary" onClick={bulkApprove} disabled={bulking}>
            {bulking ? 'Approving…' : `✓ Approve ${bulkIds.size} selected`}
          </button>
        )}
      </div>

      <div className="filters-bar">
        <input className="filter-input" placeholder="Search description, vendor, location…"
          value={filters.search} onChange={e => setFilter('search', e.target.value)}
          style={{ flex: 1, minWidth: 200 }}/>
        <select className="filter-input" value={filters.status} onChange={e => setFilter('status', e.target.value)}>
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="flagged">Flagged</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
        <select className="filter-input" value={filters.scope} onChange={e => setFilter('scope', e.target.value)}>
          <option value="">All scopes</option>
          <option value="1">Scope 1</option>
          <option value="2">Scope 2</option>
          <option value="3">Scope 3</option>
        </select>
        <select className="filter-input" value={filters.source_type} onChange={e => setFilter('source_type', e.target.value)}>
          <option value="">All sources</option>
          <option value="sap_fuel_procurement">SAP Fuel & Procurement</option>
          <option value="utility_electricity">Utility Electricity</option>
          <option value="corporate_travel">Corporate Travel</option>
        </select>
      </div>

      <div className="card" style={{ padding: 0 }}>
        {loading ? (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 200, gap: 12 }}>
            <div className="spinner"/><span style={{ color: 'var(--text-muted)' }}>Loading…</span>
          </div>
        ) : records.length === 0 ? (
          <div className="empty-state" style={{ padding: 48 }}>
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            <h3>No records match these filters</h3>
            <p style={{ fontSize: 12 }}>Try adjusting your filters or ingest new data.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ width: 36 }}>
                    <input type="checkbox" onChange={toggleAllBulk}
                      checked={bulkIds.size > 0 && bulkIds.size === records.filter(r => r.status === 'pending').length}
                      style={{ accentColor: 'var(--accent)' }}/>
                  </th>
                  <th>Date</th><th>Scope</th><th>Category</th><th>Description</th>
                  <th>Quantity</th><th style={{ textAlign: 'right' }}>CO₂e (kg)</th>
                  <th>Source</th><th>Status</th>
                </tr>
              </thead>
              <tbody>
                {records.map(rec => (
                  <tr key={rec.id} onClick={() => setSelected(rec)} style={{ cursor: 'pointer' }}>
                    <td onClick={e => e.stopPropagation()}>
                      {rec.status === 'pending' && (
                        <input type="checkbox" checked={bulkIds.has(rec.id)}
                          onChange={() => toggleBulk(rec.id)}
                          style={{ accentColor: 'var(--accent)' }}/>
                      )}
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--text-muted)' }}>
                      {rec.activity_date}
                    </td>
                    <td>
                      <div style={{ width: 8, height: 8, borderRadius: '50%', background: scopeColors[rec.scope], display: 'inline-block', marginRight: 6 }}/>
                      {rec.scope}
                    </td>
                    <td style={{ fontSize: 11, color: 'var(--text-muted)', maxWidth: 120, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {rec.category_display || rec.category}
                    </td>
                    <td style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {rec.activity_description}
                      {rec.flag_reason && <span title={rec.flag_reason} style={{ marginLeft: 6, cursor: 'help' }}>🚩</span>}
                    </td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>
                      {parseFloat(rec.normalized_quantity).toLocaleString(undefined, {maximumFractionDigits: 2})} {rec.normalized_unit}
                    </td>
                    <td style={{ textAlign: 'right', fontFamily: 'var(--font-mono)', fontSize: 13, fontWeight: 500 }}>
                      {rec.co2e_kg ? parseFloat(rec.co2e_kg).toLocaleString(undefined, {maximumFractionDigits: 1}) : '—'}
                    </td>
                    <td style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                      {rec.source_plant_code || rec.source_location || rec.source_vendor || '—'}
                    </td>
                    <td><StatusBadge status={rec.status}/></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selected && (
        <Modal record={selected} onClose={() => setSelected(null)} onAction={handleAction}/>
      )}
    </div>
  );
}
