import React, { useState, useEffect } from 'react';
import { AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts';
import api from '../api';

function MetricCard({ label, value, unit, colorClass, icon }) {
  return (
    <div className={`stat-card ${colorClass}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value ?? '—'}</div>
      <div className="stat-unit">{unit}</div>
      {icon && <div className="stat-icon">{icon}</div>}
    </div>
  );
}

const CUSTOM_TOOLTIP = ({ active, payload, label }) => {
  if (active && payload?.length) {
    return (
      <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border-bright)', borderRadius: 8, padding: '10px 14px' }}>
        <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6 }}>{label}</div>
        {payload.map((p, i) => (
          <div key={i} style={{ fontSize: 12, color: p.color }}>
            {p.name}: <strong>{typeof p.value === 'number' ? p.value.toFixed(2) : p.value} tCO₂e</strong>
          </div>
        ))}
      </div>
    );
  }
  return null;
};

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/dashboard/').then(r => { setStats(r.data); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  if (loading) return <div className="loading-screen" style={{ minHeight: 'unset', height: '60vh' }}><div className="spinner"/></div>;
  if (!stats) return null;

  const { by_scope, review_queue, monthly_trend } = stats;

  const pieData = [
    { name: 'Scope 1', value: by_scope?.scope_1 || 0, color: 'var(--scope1)' },
    { name: 'Scope 2', value: by_scope?.scope_2 || 0, color: 'var(--scope2)' },
    { name: 'Scope 3', value: by_scope?.scope_3 || 0, color: 'var(--scope3)' },
  ].filter(d => d.value > 0);

  return (
    <div>
      <div className="page-header">
        <div className="page-title">Emissions Overview</div>
        <div className="page-subtitle">Consolidated data across all ingested sources</div>
      </div>

      {/* Top stats */}
      <div className="stats-grid">
        <MetricCard label="Total Emissions" value={stats.total_co2e_tonnes?.toFixed(1)} unit="tCO₂e" colorClass="accent"/>
        <MetricCard label="Scope 1 – Direct" value={by_scope?.scope_1?.toFixed(1)} unit="tCO₂e" colorClass="scope1"/>
        <MetricCard label="Scope 2 – Electricity" value={by_scope?.scope_2?.toFixed(1)} unit="tCO₂e" colorClass="scope2"/>
        <MetricCard label="Scope 3 – Value Chain" value={by_scope?.scope_3?.toFixed(1)} unit="tCO₂e" colorClass="scope3"/>
      </div>

      {/* Review queue stats */}
      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)', marginBottom: 28 }}>
        {[
          { label: 'Pending Review', value: review_queue?.pending, color: 'var(--blue)' },
          { label: 'Flagged', value: review_queue?.flagged, color: 'var(--warn)' },
          { label: 'Approved', value: review_queue?.approved, color: 'var(--accent)' },
          { label: 'Rejected', value: review_queue?.rejected, color: 'var(--danger)' },
        ].map(({ label, value, color }) => (
          <div key={label} className="stat-card" style={{ padding: '14px 18px' }}>
            <div className="stat-label">{label}</div>
            <div className="stat-value" style={{ fontSize: 28, color }}>{value ?? 0}</div>
            <div className="stat-unit">records</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 20, marginBottom: 24 }}>
        {/* Monthly trend */}
        <div className="card">
          <div className="card-title">Monthly Emissions Trend</div>
          {monthly_trend?.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <AreaChart data={monthly_trend} margin={{ top: 5, right: 5, left: -10, bottom: 0 }}>
                <defs>
                  {[['s1', 'var(--scope1)'], ['s2', 'var(--scope2)'], ['s3', 'var(--scope3)']].map(([id, c]) => (
                    <linearGradient key={id} id={id} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={c} stopOpacity={0.25}/>
                      <stop offset="95%" stopColor={c} stopOpacity={0}/>
                    </linearGradient>
                  ))}
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false}/>
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} tickLine={false} axisLine={false}/>
                <YAxis tick={{ fontSize: 11, fill: 'var(--text-muted)' }} tickLine={false} axisLine={false}/>
                <Tooltip content={<CUSTOM_TOOLTIP/>}/>
                <Area type="monotone" dataKey="scope_1" name="Scope 1" stroke="var(--scope1)" fill="url(#s1)" strokeWidth={2}/>
                <Area type="monotone" dataKey="scope_2" name="Scope 2" stroke="var(--scope2)" fill="url(#s2)" strokeWidth={2}/>
                <Area type="monotone" dataKey="scope_3" name="Scope 3" stroke="var(--scope3)" fill="url(#s3)" strokeWidth={2}/>
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="empty-state" style={{ padding: 32 }}>No monthly data yet</div>
          )}
        </div>

        {/* Scope breakdown pie */}
        <div className="card">
          <div className="card-title">Scope Breakdown</div>
          {pieData.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={pieData} cx="50%" cy="45%" innerRadius={55} outerRadius={80} paddingAngle={3} dataKey="value">
                  {pieData.map((entry, i) => <Cell key={i} fill={entry.color} strokeWidth={0}/>)}
                </Pie>
                <Legend
                  formatter={(value, entry) => (
                    <span style={{ color: 'var(--text-muted)', fontSize: 12 }}>
                      {value}: <strong style={{ color: entry.color }}>{entry.payload.value.toFixed(1)}t</strong>
                    </span>
                  )}
                />
                <Tooltip formatter={(v) => [`${v.toFixed(2)} tCO₂e`]}/>
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="empty-state" style={{ padding: 32 }}>No data</div>
          )}
        </div>
      </div>

      {/* Recent batches */}
      <div className="card">
        <div className="card-title">Recent Ingestion Batches</div>
        {stats.recent_batches?.length > 0 ? (
          <div className="table-wrap">
            <table>
              <thead><tr>
                <th>Source Type</th><th>Filename</th><th>Rows</th><th>Errors</th><th>Status</th><th>Uploaded</th>
              </tr></thead>
              <tbody>
                {stats.recent_batches.map(b => (
                  <tr key={b.id}>
                    <td><span style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>{b.source_type}</span></td>
                    <td style={{ color: 'var(--text-muted)', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{b.filename}</td>
                    <td><strong>{b.row_count}</strong></td>
                    <td style={{ color: b.error_count > 0 ? 'var(--danger)' : 'var(--text-muted)' }}>{b.error_count}</td>
                    <td>
                      <span className={`badge badge-${b.status === 'ready_for_review' ? 'pending' : b.status === 'approved' ? 'approved' : b.status === 'failed' ? 'rejected' : 'pending'}`}>
                        {b.status}
                      </span>
                    </td>
                    <td style={{ color: 'var(--text-muted)', fontSize: 12 }}>{new Date(b.uploaded_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state">No batches yet. Upload data from the Ingest tab.</div>
        )}
      </div>
    </div>
  );
}
