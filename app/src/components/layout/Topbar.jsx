import React, { useState } from 'react';
import {
  Search,
  Bell,
  HelpCircle,
  Sun,
  Moon,
  Menu,
  ChevronDown,
  Sparkles,
  LogOut,
  User,
  Shield,
  Layers,
  Mail,
  Building,
} from 'lucide-react';
import { useTheme } from '../../contexts/ThemeContext';
import { useSidebar } from '../../contexts/SidebarContext';
import { useCommandPalette } from '../../contexts/CommandPaletteContext';
import { useAuth } from '../../contexts/AuthContext';
import { useDashboard } from '../../contexts/DashboardContext';
import { Avatar } from '../ui/Avatar';
import { motion, AnimatePresence } from 'framer-motion';

const ROLE_LABELS = {
  HOD: 'Head of Department',
  FACULTY: 'Faculty',
  STUDENT: 'Student',
  ADMIN: 'System Administrator',
};

export const Topbar = ({ onOpenNotifications, onOpenHelp }) => {
  const { theme, toggleTheme } = useTheme();
  const { toggleMobile } = useSidebar();
  const { openPalette } = useCommandPalette();
  const { user: authUser, logout } = useAuth();
  const { unreadCount } = useDashboard();
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);

  // Use real user from AuthContext, fall back to placeholder for unauthenticated edge cases
  const user = authUser
    ? {
        name: authUser.name,
        role: ROLE_LABELS[authUser.role] || authUser.role,
        email: authUser.email,
        department: authUser.department,
      }
    : { name: 'Guest', role: 'Not signed in', email: '', department: '' };

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          className="topbar-mobile-toggle"
          onClick={toggleMobile}
          aria-label="Open navigation menu"
        >
          <Menu size={20} />
        </button>

        {/* Global Search & Command Palette trigger */}
        <button
          type="button"
          className="search-trigger-btn"
          onClick={openPalette}
          title="Open Command Palette (Ctrl+K)"
        >
          <div className="search-trigger-left">
            <Search size={15} />
            <span>Search activity, student, faculty, reports...</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <span className="kbd">Ctrl</span>
            <span className="kbd">K</span>
          </div>
        </button>
      </div>

      <div className="topbar-right">
        {/* AI Quick assist button */}
        <button
          className="topbar-btn"
          onClick={openPalette}
          title="Ask AI Assistant"
          style={{ color: '#8B5CF6' }}
        >
          <Sparkles size={18} />
        </button>

        {/* Notifications */}
        <button
          className="topbar-btn"
          onClick={onOpenNotifications}
          title={unreadCount > 0 ? `${unreadCount} unread notifications` : 'Notifications'}
          aria-label="Notifications"
          style={{ position: 'relative' }}
        >
          <Bell size={18} />
          {unreadCount > 0 && (
            <span
              style={{
                position: 'absolute',
                top: '4px',
                right: '4px',
                minWidth: '16px',
                height: '16px',
                padding: '0 4px',
                borderRadius: '999px',
                backgroundColor: '#EF4444',
                color: '#FFFFFF',
                fontSize: '10px',
                fontWeight: 700,
                lineHeight: '16px',
                textAlign: 'center',
              }}
            >
              {unreadCount > 99 ? '99+' : unreadCount}
            </span>
          )}
        </button>

        {/* Help & Documentation */}
        <button
          className="topbar-btn"
          onClick={onOpenHelp}
          title="Help & Support"
          aria-label="Help"
        >
          <HelpCircle size={18} />
        </button>

        {/* Theme Toggle (Sun / Moon) */}
        <button
          className="topbar-btn"
          onClick={toggleTheme}
          title={`Switch to ${theme === 'light' ? 'Dark' : 'Light'} Mode`}
          aria-label="Toggle theme"
        >
          <motion.div
            key={theme}
            initial={{ rotate: -90, scale: 0.8, opacity: 0 }}
            animate={{ rotate: 0, scale: 1, opacity: 1 }}
            transition={{ duration: 0.2 }}
          >
            {theme === 'light' ? <Moon size={18} /> : <Sun size={18} color="#FBBF24" />}
          </motion.div>
        </button>

        {/* User Profile Menu */}
        <div style={{ position: 'relative' }}>
          <div
            className="user-profile-menu"
            onClick={() => setProfileMenuOpen((prev) => !prev)}
          >
            <Avatar name={user.name} size="sm" status="online" />
            <div className="user-info-text">
              <span className="user-name">{user.name}</span>
              <span className="user-role-label">{user.role}</span>
            </div>
            <ChevronDown size={14} color="var(--text-muted)" style={{ marginRight: '4px' }} />
          </div>

          <AnimatePresence>
            {profileMenuOpen && (
              <motion.div
                initial={{ opacity: 0, y: 6, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 6, scale: 0.96 }}
                transition={{ duration: 0.15 }}
                style={{
                  position: 'absolute',
                  top: '100%',
                  right: 0,
                  marginTop: '8px',
                  width: '240px',
                  backgroundColor: 'var(--bg-elevated)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-lg)',
                  boxShadow: 'var(--shadow-xl)',
                  zIndex: 'var(--z-dropdown)',
                  padding: '6px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '2px',
                }}
              >
                <div style={{ padding: '8px 10px', borderBottom: '1px solid var(--border-color-subtle)', marginBottom: '4px' }}>
                  <div style={{ fontWeight: 700, fontSize: '13px', color: 'var(--text-primary)' }}>{user.name}</div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '1px' }}>{user.role}</div>
                  {user.email && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px', marginTop: '4px', fontSize: '11px', color: 'var(--text-muted)' }}>
                      <Mail size={11} /> {user.email}
                    </div>
                  )}
                  {user.department && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px', marginTop: '2px', fontSize: '11px', color: 'var(--text-muted)' }}>
                      <Building size={11} /> {user.department}
                    </div>
                  )}
                </div>

                <div style={{ borderTop: '1px solid var(--border-color-subtle)', marginTop: '4px', paddingTop: '4px' }}>
                  <button
                    className="role-option"
                    style={{ width: '100%', textAlign: 'left', color: '#EF4444', background: 'transparent' }}
                    onClick={async () => {
                      setProfileMenuOpen(false);
                      await logout();
                    }}
                  >
                    <LogOut size={14} /> Sign Out
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </header>
  );
};
