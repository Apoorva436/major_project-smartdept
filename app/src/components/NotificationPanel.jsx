import React, { useEffect, useState } from 'react';
import { Drawer } from './ui/Drawer';
import { Button } from './ui/Button';
import { Badge } from './ui/Badge';
import { Sparkles, AlertTriangle, CheckCircle2, XCircle, ArrowRight, Check } from 'lucide-react';
import { useDashboard } from '../contexts/DashboardContext';
import { useSidebar } from '../contexts/SidebarContext';
import { notificationsApi } from '../api/client';

export const NotificationPanel = ({ isOpen, onClose }) => {
  const { summary, unreadCount, refreshDashboard, refreshUnreadCount } = useDashboard();
  const { setActiveNav } = useSidebar();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const data = await notificationsApi.list();
      setItems(Array.isArray(data) ? data : (summary?.notifications || []));
    } catch {
      setItems(summary?.notifications || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadNotifications();
    }
  }, [isOpen]);

  const notifications = items.length > 0 ? items : (summary?.notifications || []);

  const getIcon = (type, severity) => {
    const sev = (severity || '').toUpperCase();
    if (sev === 'CRITICAL' || type === 'danger') return <XCircle size={16} color="#EF4444" />;
    if (sev === 'HIGH' || sev === 'MEDIUM' || type === 'warning') return <AlertTriangle size={16} color="#F59E0B" />;
    if (type === 'success') return <CheckCircle2 size={16} color="#10B981" />;
    return <Sparkles size={16} color="#4F6EF7" />;
  };

  const handleMarkRead = async (id) => {
    try {
      await notificationsApi.markRead(id);
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, isRead: true } : n)));
      await refreshUnreadCount();
      await refreshDashboard();
    } catch {
      // ignore transient error
    }
  };

  const handleMarkAllRead = async () => {
    await notificationsApi.markAllRead().catch(() => null);
    setItems((prev) => prev.map((n) => ({ ...n, isRead: true })));
    await refreshUnreadCount();
    await refreshDashboard();
  };

  const handleNavigate = (n) => {
    if (!n.isRead) {
      handleMarkRead(n.id);
    }
    const dest = n.actionDestination || 'activities';
    setActiveNav(dest);
    onClose();
  };

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title="Notification Center"
      subtitle={`${unreadCount} unread • ${notifications.length} PostgreSQL alerts`}
      footer={
        <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%' }}>
          <Button variant="ghost" size="xs" onClick={handleMarkAllRead}>
            Mark all as read
          </Button>
          <div style={{ display: 'flex', gap: '8px' }}>
            <Button
              variant="outline"
              size="xs"
              onClick={() => {
                setActiveNav('notifications');
                onClose();
              }}
            >
              Open Full View
            </Button>
            <Button variant="secondary" size="xs" onClick={onClose}>
              Close
            </Button>
          </div>
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {loading && notifications.length === 0 ? (
          <div style={{ padding: '24px', textAlign: 'center', fontSize: '13px', color: 'var(--text-muted)' }}>
            Loading notifications from PostgreSQL...
          </div>
        ) : notifications.length === 0 ? (
          <div style={{ padding: '24px', textAlign: 'center', fontSize: '13px', color: 'var(--text-muted)' }}>
            No notifications found.
          </div>
        ) : (
          notifications.map((n) => (
            <div
              key={n.id}
              style={{
                padding: '12px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: n.isRead ? 'var(--bg-surface-hover)' : 'rgba(79, 110, 247, 0.06)',
                border: n.isRead ? '1px solid var(--border-color-subtle)' : '1px solid rgba(79, 110, 247, 0.25)',
                display: 'flex',
                gap: '12px',
                alignItems: 'flex-start',
                opacity: n.isRead ? 0.78 : 1,
              }}
            >
              <div
                style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border-color)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                {getIcon(n.type, n.severity)}
              </div>

              <div style={{ flex: 1 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: '6px', alignItems: 'center', marginBottom: '2px' }}>
                  <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>
                    {n.title}
                  </div>
                  {n.severity && n.severity !== 'INFO' && (
                    <Badge status={n.severity === 'CRITICAL' || n.severity === 'HIGH' ? 'rejected' : 'pending'}>
                      {n.severity}
                    </Badge>
                  )}
                </div>
                <div style={{ fontSize: '12px', color: 'var(--text-secondary)', lineHeight: 1.4, marginBottom: '8px' }}>
                  {n.message || n.desc}
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                  <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>{n.time}</span>
                  <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                    {!n.isRead && (
                      <button
                        type="button"
                        onClick={() => handleMarkRead(n.id)}
                        style={{
                          background: 'transparent',
                          color: '#10B981',
                          fontSize: '11px',
                          fontWeight: 600,
                          display: 'flex',
                          alignItems: 'center',
                          gap: '3px',
                          cursor: 'pointer',
                          padding: 0,
                        }}
                      >
                        <Check size={12} />
                        Mark read
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleNavigate(n)}
                      style={{
                        background: 'transparent',
                        color: 'var(--color-brand-primary)',
                        fontSize: '11px',
                        fontWeight: 600,
                        display: 'flex',
                        alignItems: 'center',
                        gap: '3px',
                        cursor: 'pointer',
                        padding: 0,
                      }}
                    >
                      <span>View</span>
                      <ArrowRight size={11} />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </Drawer>
  );
};
