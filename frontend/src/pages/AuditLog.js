import React, { useState, useEffect } from 'react';
import api from '../api';

const ACTION_LABELS = {
  approve_record: { label: 'Approved', color: 'var(--accent)', icon: '✓' },
  reject_record: { label: 'Rejected', color: 'var(--danger)', icon: '✕' },
  flag_record: { label: 'Flagged', color: 'var(--warn)', icon: '🚩' },
  bulk_approve: { label: 'Bulk Approve', color: 'var(--accent)', icon: '⚡' },
  ingest_file: { label: 'Ingested', color: 'var(--blue)', icon: '↑' },
  edit_field: { label: 'Edited', color: 'var(--text-muted)', icon: '✎' },
};

export default function AuditLog() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/audit-log/').then(r => {
      const data = Array.isArray(r.data) ? r.data : (r.data.results || []);
      setLogs(data);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  return (
    <div>
      <div className="page-header">
        <div className="page-title">Audit Log</div>
        <div className="page-subtitle">Immutable record of all analyst actions and ingestion events</div>
      </div>

      <div className="card" style={{ padding: 0 }}>
        {loading ? (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 200, gap: 12 }}>
            <div className="spinner"/>
          </div>
        ) : logs.length === 0 ? (
          <div className="empty-state" style={{ padding: 48 }}>
            <h3>No audit events yet</h3>
            <p style={{ fontSize: 12 }}>Actions on records and ingestion batches appear here.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr>
                <th>Timestamp</th><th>Action</th><th>User</th><th>Detail</th>
              </tr></thead>
              <tbody>
                {logs.map(log => {
                  const meta = ACTION_LABELS[log.action] || { label: log.action, color: 'var(--text-muted)', icon: '•' };
                  return (
                    <tr key={log.id}>
                      <td style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                        {new Date(log.timestamp).toLocaleString()}
                      </td>
                      <td>
                        <span style={{
                          display: 'inline-flex', alignItems: 'center', gap: 5,
                          background: `${meta.color}18`, color: meta.color,
                          padding: '2px 8px', borderRadius: 100, fontSize: 11, fontWeight: 500,
                          border: `1px solid ${meta.color}30`,
                        }}>
                          {meta.icon} {meta.label}
                        </span>
                      </td>
                      <td style={{ fontSize: 13, fontWeight: 500 }}>{log.user_name}</td>
                      <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        {log.action === 'ingest_file' ? (
                          <span>
                            <strong style={{ color: 'var(--text)' }}>{log.detail?.filename}</strong>
                            {' · '}{log.detail?.source_type}
                            {' · '}{log.detail?.rows_ingested} rows
                          </span>
                        ) : log.action === 'bulk_approve' ? (
                          <span>{log.detail?.count} records approved</span>
                        ) : log.detail?.note ? (
                          <span>{log.detail.note}</span>
                        ) : log.detail?.reason ? (
                          <span>{log.detail.reason}</span>
                        ) : (
                          <span style={{ color: 'var(--text-dim)' }}>—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
