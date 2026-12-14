import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { dashboardApi, notificationsApi } from '../api/client';
import { useAuth } from './AuthContext';

const DashboardContext = createContext(null);

export const DashboardProvider = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [summary, setSummary] = useState(null);
  const [directory, setDirectory] = useState({ departments: [], faculty: [], students: [] });
  const [unreadCount, setUnreadCount] = useState(0);
  const [registrationRevision, setRegistrationRevision] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const bumpRegistrationRevision = useCallback(() => {
    setRegistrationRevision((prev) => prev + 1);
  }, []);

  const refreshDashboard = useCallback(async () => {
    if (!isAuthenticated) {
      setSummary(null);
      setDirectory({ departments: [], faculty: [], students: [] });
      setUnreadCount(0);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [sumData, dirData, unreadData] = await Promise.all([
        dashboardApi.getSummary(),
        dashboardApi.getDirectory(),
        notificationsApi.getUnreadCount().catch(() => ({ unread_count: 0 })),
      ]);
      setSummary(sumData);
      setDirectory(dirData || { departments: [], faculty: [], students: [] });
      const fallbackUnread = (sumData?.notifications || []).filter((n) => !n.isRead).length;
      setUnreadCount(
        typeof unreadData?.unread_count === 'number'
          ? unreadData.unread_count
          : (typeof sumData?.unread_notifications_count === 'number' ? sumData.unread_notifications_count : fallbackUnread)
      );
    } catch (err) {
      setError(err.message || 'Failed to load dashboard data from PostgreSQL.');
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  const refreshUnreadCount = useCallback(async () => {
    if (!isAuthenticated) {
      setUnreadCount(0);
      return 0;
    }
    try {
      const data = await notificationsApi.getUnreadCount();
      const cnt = data?.unread_count ?? 0;
      setUnreadCount(cnt);
      return cnt;
    } catch {
      return unreadCount;
    }
  }, [isAuthenticated, unreadCount]);

  useEffect(() => {
    refreshDashboard();
  }, [refreshDashboard]);

  return (
    <DashboardContext.Provider
      value={{
        summary,
        directory,
        unreadCount,
        registrationRevision,
        loading,
        error,
        refreshDashboard,
        refreshUnreadCount,
        bumpRegistrationRevision,
      }}
    >
      {children}
    </DashboardContext.Provider>
  );
};

export const useDashboard = () => {
  const ctx = useContext(DashboardContext);
  if (!ctx) throw new Error('useDashboard must be used within DashboardProvider');
  return ctx;
};
