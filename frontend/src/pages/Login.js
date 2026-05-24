import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../App';

export default function Login() {
  const [creds, setCreds] = useState({ username: '', password: '' });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const submit = async e => {
    e.preventDefault();
    setError(''); setLoading(true);
    try {
      await login(creds.username, creds.password);
      navigate('/');
    } catch {
      setError('Invalid username or password.');
    } finally { setLoading(false); }
  };

  return (
    <div style={{
      minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'var(--bg)', padding: '24px',
    }}>
      <div style={{ width: '100%', maxWidth: 380 }}>
        {/* Logo */}
        <div style={{ textAlign: 'center', marginBottom: 36 }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 12, marginBottom: 8 }}>
            <svg width="36" height="36" viewBox="0 0 36 36" fill="none">
              <circle cx="18" cy="18" r="17" stroke="#22d3a0" strokeWidth="1.5"/>
              <path d="M9 24 C9 15 18 10 27 13" stroke="#22d3a0" strokeWidth="2.5" strokeLinecap="round"/>
              <path d="M9 24 C13 18 22 15 27 18" stroke="#22d3a0" strokeWidth="1.5" strokeLinecap="round" opacity="0.6"/>
              <circle cx="18" cy="18" r="2.5" fill="#22d3a0"/>
            </svg>
            <span style={{ fontFamily: 'var(--font-head)', fontSize: 22, fontWeight: 700, letterSpacing: -0.5 }}>
              Breathe ESG
            </span>
          </div>
          <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>Emissions data ingestion & review</div>
        </div>

        <form onSubmit={submit} style={{
          background: 'var(--bg-card)', border: '1px solid var(--border)',
          borderRadius: 'var(--radius-lg)', padding: '28px 32px',
        }}>
          <div style={{ marginBottom: 16 }}>
            <label style={{ display: 'block', fontSize: 12, color: 'var(--text-muted)', marginBottom: 6, fontWeight: 500 }}>
              Username
            </label>
            <input
              className="filter-input"
              style={{ width: '100%' }}
              value={creds.username}
              onChange={e => setCreds(p => ({ ...p, username: e.target.value }))}
              placeholder="analyst"
              autoFocus
            />
          </div>
          <div style={{ marginBottom: 20 }}>
            <label style={{ display: 'block', fontSize: 12, color: 'var(--text-muted)', marginBottom: 6, fontWeight: 500 }}>
              Password
            </label>
            <input
              className="filter-input"
              style={{ width: '100%' }}
              type="password"
              value={creds.password}
              onChange={e => setCreds(p => ({ ...p, password: e.target.value }))}
              placeholder="••••••••"
            />
          </div>
          {error && <div className="alert alert-error" style={{ marginBottom: 16 }}>{error}</div>}
          <button className="btn btn-primary" style={{ width: '100%', justifyContent: 'center', padding: '10px' }}
            disabled={loading} type="submit">
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>

        <div style={{
          marginTop: 16, background: 'var(--bg-card)', border: '1px solid var(--border)',
          borderRadius: 'var(--radius)', padding: '12px 16px',
        }}>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.8px' }}>Demo credentials</div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--text)', lineHeight: 1.8 }}>
            analyst / demo1234<br/>
            admin / demo1234
          </div>
        </div>
      </div>
    </div>
  );
}
