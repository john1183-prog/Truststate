import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, Link } from 'react-router-dom';
import { AuthProvider, useAuth } from './auth/AuthContext';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { RoleEnum } from './types';
import { HomePage } from './pages/HomePage';
import { AgentDashboard } from './pages/AgentDashboard';
import { PropertyDetailPage } from './pages/PropertyDetailPage';
import { AdminDashboard } from './pages/AdminDashboard';
import { LegalServicesPage } from './pages/LegalServicesPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { LawyerDashboard } from './pages/LawyerDashboard';
import { SavedPropertiesPage } from './pages/SavedPropertiesPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { SavedPropertiesProvider } from './hooks/useSavedProperties';
import { UnauthorizedPage } from './pages/UnauthorizedPage';
import { LogIn, LogOut, LayoutDashboard, ShieldCheck, Heart, Menu, X } from 'lucide-react';

const AppNavbar: React.FC = () => {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleSignOut = async () => {
    await logout();
    setMobileMenuOpen(false);
  };

  return (
    <header className="bg-[#101114] sticky top-0 z-40 border-b border-white/10 shadow-[0_8px_30px_rgba(0,0,0,0.16)]">
      <div className="max-w-7xl mx-auto px-4 min-h-[4.5rem] flex flex-wrap items-center justify-between gap-4">
        {/* Wordmark */}
        <Link to="/" onClick={() => setMobileMenuOpen(false)} className="text-[1.3rem] font-black tracking-[-0.07em] text-white shrink-0 py-2">
          TRUST<span className="text-[#C9A84C]">ESTATE</span>
        </Link>

        <button type="button" className="sm:hidden inline-flex items-center justify-center rounded-xl border border-white/15 bg-white/5 p-2.5 text-white hover:bg-white/10 transition-colors" aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'} aria-expanded={mobileMenuOpen} aria-controls="primary-navigation" onClick={() => setMobileMenuOpen((open) => !open)}>{mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}</button>

        {/* Nav links */}
        <nav id="primary-navigation" className={`${mobileMenuOpen ? 'flex' : 'hidden'} w-full pb-3 flex-col items-stretch gap-2 sm:flex sm:w-auto sm:pb-0 sm:flex-row sm:items-center sm:gap-2 md:gap-4`}>
          <Link
            to="/"
            onClick={() => setMobileMenuOpen(false)}
            className="text-sm font-medium text-white/70 hover:text-white transition-colors px-2 py-2"
          >
            Browse
          </Link>
          <Link to="/saved" onClick={() => setMobileMenuOpen(false)} className="inline-flex items-center gap-1.5 text-sm font-medium text-white/70 hover:text-[#C9A84C] transition-colors">
            <Heart size={15} /> Saved
          </Link>
          <Link
            to="/legal" onClick={() => setMobileMenuOpen(false)}
            className="text-sm font-medium text-white/70 hover:text-[#C9A84C] transition-colors"
          >
            Legal Services
          </Link>

          {!isLoading && isAuthenticated && user ? (
            <>
              {user.role === RoleEnum.agent && (
                <Link
                  to="/agent" onClick={() => setMobileMenuOpen(false)}
                  className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-bold bg-[#C9A84C] hover:bg-[#b8963e] text-black px-3 sm:px-4 py-2 rounded-lg transition-colors"
                >
                  <LayoutDashboard size={15} />
                  <span>Agent Dashboard</span>
                </Link>
              )}

              {user.role === RoleEnum.lawyer && (
                <Link to="/lawyer" onClick={() => setMobileMenuOpen(false)} className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-bold bg-[#C9A84C] hover:bg-[#b8963e] text-black px-3 sm:px-4 py-2 rounded-lg transition-colors">
                  <LayoutDashboard size={15} /><span>Legal Workspace</span>
                </Link>
              )}

              {user.role === RoleEnum.admin && (
                <Link
                  to="/admin" onClick={() => setMobileMenuOpen(false)}
                  className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-bold bg-[#C9A84C] hover:bg-[#b8963e] text-black px-3 sm:px-4 py-2 rounded-lg transition-colors"
                >
                  <ShieldCheck size={15} />
                  <span>Admin Dashboard</span>
                </Link>
              )}

              <div className="hidden md:flex items-center gap-2 pl-2 border-l border-white/10">
                <span className="text-xs font-semibold text-white truncate max-w-[140px]">
                  {user.name}
                </span>
                <span className="text-[10px] font-black uppercase tracking-wider bg-white/10 text-[#C9A84C] px-2 py-0.5 rounded-full">
                  {user.role}
                </span>
              </div>

              <button
                type="button"
                onClick={handleSignOut}
                className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-white/80 hover:text-white border border-white/15 hover:border-white/30 px-3 py-1.5 rounded-lg transition-colors"
              >
                <LogOut size={15} />
                <span>Sign Out</span>
              </button>
            </>
          ) : (
            <>
              <Link
                to="/agent"
                onClick={() => setMobileMenuOpen(false)}
                className="text-xs sm:text-sm font-bold bg-[#C9A84C] hover:bg-[#b8963e] text-black px-3 sm:px-4 py-2 rounded-lg transition-colors"
              >
                List Property
              </Link>
              {!isLoading && (
                <Link to="/register" onClick={() => setMobileMenuOpen(false)} className="text-xs sm:text-sm font-bold text-[#C9A84C] hover:text-white px-2 py-2">Join</Link>
              )}
              {!isLoading && (
                <Link
                  to="/login" onClick={() => setMobileMenuOpen(false)}
                  className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-white/80 hover:text-[#C9A84C] border border-white/15 hover:border-[#C9A84C]/50 px-3 py-1.5 rounded-lg transition-colors"
                >
                  <LogIn size={15} />
                  <span>Sign In</span>
                </Link>
              )}
            </>
          )}
        </nav>
      </div>
    </header>
  );
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <SavedPropertiesProvider>
      <BrowserRouter>
        <div className="min-h-screen flex flex-col">
          {/* ── Navbar — black + gold ───────────────────────────────────── */}
          <AppNavbar />

          <main className="flex-1 flex flex-col">
            <Routes>
              {/* Public Routes */}
              <Route path="/" element={<HomePage />} />
              <Route path="/saved" element={<SavedPropertiesPage />} />
              <Route path="/legal" element={<LegalServicesPage />} />
              <Route path="/property/:id" element={<PropertyDetailPage />} />

              {/* Auth & Error Routes */}
              <Route path="/login" element={<LoginPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/unauthorized" element={<UnauthorizedPage />} />

              {/* Agent Protected Routes */}
              <Route element={<ProtectedRoute allowedRoles={[RoleEnum.agent]} />}>
                <Route path="/agent" element={<AgentDashboard />} />
              </Route>

              {/* Lawyer Protected Routes */}
              <Route element={<ProtectedRoute allowedRoles={[RoleEnum.lawyer]} />}>
                <Route path="/lawyer" element={<LawyerDashboard />} />
              </Route>

              {/* Admin Protected Routes */}
              <Route element={<ProtectedRoute allowedRoles={[RoleEnum.admin]} />}>
                <Route path="/admin" element={<AdminDashboard />} />
              </Route>
            </Routes>
          </main>

          {/* ── Footer ─────────────────────────────────────────────────── */}
          <footer className="bg-[#101114] text-white/55 text-xs text-center leading-relaxed py-7 px-4 border-t border-white/10">
            © {new Date().getFullYear()} TrustEstate — Admin-reviewed property discovery for Nigeria.
            Always verify agent identity before making any payments.
            {' · '}
            <Link to="/legal" className="hover:text-white/70 transition-colors">Legal Services</Link>
            {' · '}
            <Link to="/admin" className="hover:text-white/70 transition-colors">Admin</Link>
          </footer>
        </div>
      </BrowserRouter>
      </SavedPropertiesProvider>
    </AuthProvider>
  );
};

export default App;
