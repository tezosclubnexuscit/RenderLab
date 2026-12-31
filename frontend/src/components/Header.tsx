import React, { useState, useEffect, useRef } from 'react';
import {
  Settings,
  Cpu,
  Key,
  Volume2,
  VolumeX,
  Home,
  Code2,
  Compass,
  Trophy,
  Menu,
  X,
  Palette,
} from 'lucide-react';
import { LLMConfig, UserProgress } from '../types';
import { useTheme } from '../context/ThemeContext';
import { marioSound } from '../services/soundService';

export type NavTab = 'landing' | 'workspace' | 'browser' | 'progress';

interface NavItemConfig {
  id: NavTab;
  label: string;
  desktopPrefix?: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  activeClass: string;
}

const NAV_ITEMS: NavItemConfig[] = [
  {
    id: 'landing',
    label: 'TITLE',
    desktopPrefix: '1P ',
    description: 'Home & overview',
    icon: Home,
    activeClass: 'bg-[#e52521] text-white border-2 border-black shadow-[2px_2px_0px_#000]',
  },
  {
    id: 'workspace',
    label: 'STAGE',
    description: 'Active challenge workspace',
    icon: Code2,
    activeClass: 'bg-[#00a800] text-white border-2 border-black shadow-[2px_2px_0px_#000]',
  },
  {
    id: 'browser',
    label: 'WARP ZONE',
    description: 'Browse all problems',
    icon: Compass,
    activeClass: 'bg-[#0050d0] text-white border-2 border-black shadow-[2px_2px_0px_#000]',
  },
  {
    id: 'progress',
    label: 'SCORE',
    description: 'Progress & stats dashboard',
    icon: Trophy,
    activeClass: 'bg-[#fc9838] text-black border-2 border-black shadow-[2px_2px_0px_#000]',
  },
];

interface HeaderProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  onOpenSettings: () => void;
  onOpenGenerator: () => void;
  llmConfig: LLMConfig | null;
  progress: UserProgress | null;
}

export const Header: React.FC<HeaderProps> = ({
  activeTab,
  setActiveTab,
  onOpenSettings,
  onOpenGenerator,
  llmConfig,
  progress,
}) => {
  const { theme, toggleTheme } = useTheme();
  const [isMuted, setIsMuted] = useState(marioSound.isMuted());
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const headerRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);

  const isLight = theme === 'light';
  const isUnderground = theme === 'mario-underground';
  const isCastle = theme === 'mario-castle';

  const isCloudProvider =
    llmConfig?.provider && ['gemini', 'openai', 'groq', 'anthropic'].includes(llmConfig.provider);

  useEffect(() => {
    if (!isMobileMenuOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsMobileMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    };

    const handlePointerOutside = (event: MouseEvent | TouchEvent) => {
      if (headerRef.current && !headerRef.current.contains(event.target as Node)) {
        setIsMobileMenuOpen(false);
      }
    };

    const handleResize = () => {
      if (window.matchMedia('(min-width: 64rem)').matches) {
        setIsMobileMenuOpen(false);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handlePointerOutside);
    document.addEventListener('touchstart', handlePointerOutside);
    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handlePointerOutside);
      document.removeEventListener('touchstart', handlePointerOutside);
      window.removeEventListener('resize', handleResize);
    };
  }, [isMobileMenuOpen]);

  const handleTabClick = (tab: NavTab) => {
    marioSound.playPipe();
    setActiveTab(tab);
    setIsMobileMenuOpen(false);
  };

  const handleCoinClick = () => {
    marioSound.playCoin();
  };

  const handleToggleSound = () => {
    const enabled = marioSound.toggleMute();
    setIsMuted(!enabled);
  };

  // Calculate Mario Score and Coins from user progress
  const score = progress
    ? (progress.solved_count * 1000 + (progress.streak || 0) * 200).toString().padStart(6, '0')
    : '000000';
  const coins = progress ? (progress.solved_count * 5 + 3).toString().padStart(2, '0') : '03';

  const getThemeLabel = () => {
    switch (theme) {
      case 'mario-overworld':
        return 'WORLD 1-1';
      case 'mario-underground':
        return 'WORLD 1-2';
      case 'mario-castle':
        return 'WORLD 8-4';
      case 'dark':
        return 'RETRO DARK';
      case 'light':
        return 'CLASSIC LIGHT';
      default:
        return 'MARIO';
    }
  };

  // Header background & border classes per theme
  const headerThemeClass = isLight
    ? 'bg-white text-slate-900 border-b-4 border-[#fcb400] shadow-sm'
    : isUnderground
    ? 'bg-[#050710] text-slate-100 border-b-4 border-[#2038ec] shadow-[0_4px_0_0_#2038ec]'
    : isCastle
    ? 'bg-[#080202] text-amber-100 border-b-4 border-[#d82800] shadow-[0_4px_0_0_#d82800]'
    : 'bg-[#000000] text-white border-b-4 border-[#fcb400] shadow-[0_4px_0_0_rgba(0,0,0,0.5)]';

  // Inactive tab styling per theme
  const inactiveTabClass = isLight
    ? 'text-slate-700 hover:text-black hover:bg-slate-100 border-2 border-transparent'
    : isUnderground
    ? 'text-slate-400 hover:text-white hover:bg-[#12182b] border-2 border-transparent'
    : isCastle
    ? 'text-amber-300/70 hover:text-amber-100 hover:bg-[#1c0a0a] border-2 border-transparent'
    : 'text-slate-300 hover:text-white hover:bg-slate-800 border-2 border-transparent';

  // Mobile drawer surface styling per theme
  const mobileDrawerClass = isLight
    ? 'bg-white border-t-2 border-b-4 border-[#fcb400] text-slate-900 shadow-[0_6px_0_0_rgba(0,0,0,0.2)]'
    : isUnderground
    ? 'bg-[#080c1c] border-t-2 border-b-4 border-[#2038ec] text-slate-100 shadow-[0_6px_0_0_#2038ec]'
    : isCastle
    ? 'bg-[#120404] border-t-2 border-b-4 border-[#d82800] text-amber-100 shadow-[0_6px_0_0_#d82800]'
    : 'bg-[#0a0a0a] border-t-2 border-b-4 border-[#fcb400] text-white shadow-[0_6px_0_0_rgba(0,0,0,0.65)]';

  // Inactive mobile drawer button styling per theme (retro hard-border card)
  const mobileInactiveItemClass = isLight
    ? 'bg-slate-50 text-slate-800 hover:bg-slate-100 border-black'
    : isUnderground
    ? 'bg-[#12182b] text-slate-200 hover:bg-[#1a2240] border-[#2038ec]'
    : isCastle
    ? 'bg-[#1c0a0a] text-amber-200 hover:bg-[#2c1212] border-[#d82800]'
    : 'bg-slate-900 text-slate-200 hover:bg-slate-800 border-black';

  const focusRingClass = isLight
    ? 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0050d0] focus-visible:ring-offset-1'
    : isUnderground
    ? 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#5c94fc] focus-visible:ring-offset-1 focus-visible:ring-offset-[#050710]'
    : isCastle
    ? 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#fcd800] focus-visible:ring-offset-1 focus-visible:ring-offset-[#080202]'
    : 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#fcd800] focus-visible:ring-offset-1 focus-visible:ring-offset-black';

  return (
    <header ref={headerRef} className={`${headerThemeClass} sticky top-0 z-40 max-w-[100dvw] select-none`}>
      <div className="h-16 px-3 md:px-4 2xl:px-6 flex items-center justify-between gap-3 max-[320px]:pr-4 max-[260px]:h-auto max-[260px]:min-h-16 max-[260px]:flex-wrap max-[260px]:gap-1 max-[260px]:py-2">
        {/* Left: Mario Brand Logo & Desktop Navigation */}
        <div className="flex items-center gap-2 xl:gap-4 2xl:gap-6 shrink-0">
          {/* Retro Mario Badge Logo */}
          <button
            type="button"
            onClick={() => handleTabClick('landing')}
            className={`flex items-center space-x-2.5 cursor-pointer group shrink-0 text-left ${focusRingClass}`}
            title="Super RenderLab — Title Screen"
            aria-label="Super RenderLab — Go to Title Screen"
          >
            {/* Super Mario Mushroom Icon */}
            <div className="w-9 h-9 flex items-center justify-center group-hover:scale-110 transition-transform drop-shadow-[2px_2px_0px_#000000]">
              <img src="/favicon.svg" alt="Super Mario Mushroom" className="w-8 h-8 [image-rendering:pixelated]" />
            </div>
            <span className={`hidden min-[360px]:inline sm:hidden lg:inline xl:hidden font-arcade text-[9px] whitespace-nowrap ${
              isLight ? 'text-[#b84418]' : isUnderground ? 'text-[#5c94fc]' : 'text-[#fcd800]'
            }`}>
              RENDERLAB
            </span>
            <div className="hidden sm:block lg:hidden xl:block">
              <div className="flex items-center space-x-1">
                <span
                  className={`font-arcade text-[10px] 2xl:text-xs tracking-wider whitespace-nowrap ${
                    isLight
                      ? 'text-[#b84418] drop-shadow-[1px_1px_0px_#fcd800]'
                      : isCastle
                      ? 'text-[#fcd800] drop-shadow-[2px_2px_0px_#d82800]'
                      : isUnderground
                      ? 'text-[#5c94fc] drop-shadow-[2px_2px_0px_#2038ec]'
                      : 'text-[#fcd800] drop-shadow-[2px_2px_0px_#b84418]'
                  }`}
                >
                  SUPER RENDERLAB
                </span>
              </div>
              <div
                className={`text-[8px] font-arcade tracking-widest whitespace-nowrap ${
                  isLight
                    ? 'text-[#0050d0]'
                    : isUnderground
                    ? 'text-[#38bdf8]'
                    : isCastle
                    ? 'text-amber-400'
                    : 'text-[#5c94fc]'
                }`}
              >
                WEB PRACTICE SUITE
              </div>
            </div>
          </button>

          {/* Desktop Navigation Menu (compact controls below 2xl) */}
          <nav
            aria-label="Main navigation"
            className="hidden lg:flex shrink-0 items-center gap-1 2xl:gap-1.5"
          >
            {NAV_ITEMS.map(({ id, label, desktopPrefix, icon: Icon, activeClass }) => {
              const isActive = activeTab === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => handleTabClick(id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={`shrink-0 px-2 2xl:px-2.5 py-1.5 text-[10px] 2xl:text-[11px] font-arcade flex items-center gap-1.5 whitespace-nowrap transition-all cursor-pointer ${focusRingClass} ${
                    isActive ? activeClass : inactiveTabClass
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {desktopPrefix && (
                      <span className="hidden 2xl:inline">{desktopPrefix}</span>
                    )}
                    {label}
                  </span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Center/Right HUD: Score, Coins & Actions */}
        <div className="flex items-center gap-1.5 sm:gap-2 2xl:gap-3 shrink-0 max-[260px]:contents">
          {/* Mario HUD Display */}
          <div className="hidden lg:flex shrink-0 items-center gap-2 2xl:gap-3 font-arcade text-xs">
            {/* MARIO & SCORE */}
            <div data-header-score className="text-center shrink-0 whitespace-nowrap">
              <div className="text-[#e52521] text-[10px] font-arcade" style={{ color: '#e52521' }}>
                MARIO
              </div>
              <div
                className={`font-arcade tracking-normal 2xl:tracking-wider text-[10px] 2xl:text-xs font-bold ${
                  isLight
                    ? 'text-slate-950'
                    : isCastle
                    ? 'text-amber-200'
                    : isUnderground
                    ? 'text-slate-100'
                    : 'text-white'
                }`}
              >
                {score}
              </div>
            </div>

            {/* COINS COUNTER */}
            <button
              type="button"
              onClick={handleCoinClick}
              className={`flex shrink-0 items-center space-x-1.5 whitespace-nowrap cursor-pointer px-2 py-1 border-2 shadow-[2px_2px_0px_#000] hover:scale-105 transition-transform select-none ${focusRingClass} ${
                isLight
                  ? 'bg-amber-50 text-slate-950 border-[#fcb400]'
                  : isUnderground
                  ? 'bg-[#12182b] text-[#5c94fc] border-[#2038ec]'
                  : isCastle
                  ? 'bg-[#1c0a0a] text-amber-300 border-[#d82800]'
                  : 'bg-[#000000] text-white border-[#fcb400]'
              }`}
              title="Click for Mario Coin Chime!"
              aria-label={`${coins} coins. Play Mario coin chime`}
            >
              {/* Pixel Mario Coin SVG */}
              <svg className="w-3.5 h-3.5 mario-coin shrink-0" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <rect x="5" y="1" width="6" height="14" fill="#fc9838" stroke="#000" strokeWidth="0.8" />
                <rect x="3" y="3" width="10" height="10" fill="#fcd800" stroke="#000" strokeWidth="0.8" />
                <rect x="6" y="4" width="4" height="8" fill="#fcb400" />
                <rect x="7" y="5" width="2" height="6" fill="#ffffff" />
              </svg>
              <span
                className={`font-arcade text-[10px] font-bold ${
                  isLight
                    ? 'text-amber-950'
                    : isCastle
                    ? 'text-amber-300'
                    : isUnderground
                    ? 'text-cyan-300'
                    : 'text-[#fcd800]'
                }`}
              >
                x{coins}
              </span>
            </button>
          </div>

          {/* AI Question Block CTA */}
          <button
            type="button"
            onClick={() => {
              marioSound.playBlockBump();
              onOpenGenerator();
            }}
            className={`mario-btn mario-question-block shrink-0 px-2 2xl:px-3 py-1.5 text-[10px] md:text-xs font-arcade flex items-center space-x-1 text-black font-extrabold cursor-pointer whitespace-nowrap ${focusRingClass}`}
            title="Hit the Question Block to Generate a Challenge with AI!"
            aria-label="Generate AI Challenge"
          >
            <span className="text-amber-900 font-black animate-pulse">[ ? ]</span>
            <span className="hidden xl:inline">AI LEVEL</span>
          </button>

          {/* AI Settings / Pipe Config */}
          <button
            type="button"
            onClick={() => {
              marioSound.playJump();
              onOpenSettings();
            }}
            className={`mario-btn shrink-0 px-2 py-1.5 text-[10px] font-arcade flex items-center space-x-1 ${focusRingClass} ${
              isLight
                ? 'bg-slate-100 text-slate-800 border-2 border-black hover:bg-slate-200'
                : isUnderground
                ? 'bg-[#12182b] text-slate-200 border-[#2038ec]'
                : isCastle
                ? 'bg-[#1c0a0a] text-amber-200 border-[#d82800]'
                : 'bg-[#1e293b] text-white'
            }`}
            title={`Configure AI Provider (${llmConfig?.provider || 'AI'})`}
            aria-label="Configure AI Provider"
          >
            {isCloudProvider ? (
              <Key className="w-3.5 h-3.5 text-amber-500" />
            ) : (
              <Cpu className="w-3.5 h-3.5 text-blue-600 dark:text-cyan-400" />
            )}
            <span className="hidden xl:inline uppercase text-[9px] whitespace-nowrap">
              {llmConfig?.provider || 'AI'}
            </span>
            <Settings className={`w-3 h-3 ${isLight ? 'text-slate-600' : 'text-slate-400'}`} />
          </button>

          {/* Sound SFX Toggle */}
          <button
            type="button"
            onClick={handleToggleSound}
            className={`hidden sm:inline-flex shrink-0 items-center justify-center p-1.5 border-2 border-black text-xs font-arcade transition-all cursor-pointer ${focusRingClass} ${
              isMuted
                ? isLight
                  ? 'bg-slate-200 text-slate-600 shadow-[2px_2px_0px_#000]'
                  : isUnderground
                  ? 'bg-[#12182b] text-slate-500 shadow-[2px_2px_0px_#000]'
                  : isCastle
                  ? 'bg-[#1c0a0a] text-amber-500/50 shadow-[2px_2px_0px_#000]'
                  : 'bg-slate-800 text-slate-400 shadow-[2px_2px_0px_#000]'
                : 'bg-[#00a800] text-white shadow-[2px_2px_0px_#000]'
            }`}
            title={isMuted ? 'Unmute 8-Bit Mario SFX' : 'Mute Mario SFX'}
            aria-label="Toggle Sound"
            aria-pressed={!isMuted}
          >
            {isMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
          </button>

          {/* Theme World Switcher */}
          <button
            type="button"
            onClick={() => {
              marioSound.playJump();
              toggleTheme();
            }}
            className={`hidden sm:inline-flex shrink-0 items-center gap-1 px-2 py-1.5 text-[9px] font-arcade border-2 border-black shadow-[2px_2px_0px_#000] transition-colors whitespace-nowrap cursor-pointer ${focusRingClass} ${
              isUnderground
                ? 'bg-[#2038ec] text-white hover:bg-[#3850fc]'
                : isCastle
                ? 'bg-[#d82800] text-white hover:bg-[#f04020]'
                : isLight
                ? 'bg-[#0050d0] text-white hover:bg-[#2070f0]'
                : 'bg-[#b84418] text-white hover:bg-[#d85820]'
            }`}
            title={`Switch Mario Theme World (${getThemeLabel()})`}
            aria-label="Switch Theme"
          >
            <Palette className="w-3 h-3 shrink-0" aria-hidden="true" />
            <span className="hidden min-[1360px]:inline">{getThemeLabel()}</span>
          </button>

          {/* Mobile Hamburger Menu Button */}
          <button
            ref={menuButtonRef}
            type="button"
            onClick={() => setIsMobileMenuOpen((prev) => !prev)}
            aria-label={isMobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={isMobileMenuOpen}
            aria-controls="mobile-nav-menu"
            className={`lg:hidden shrink-0 inline-flex items-center justify-center p-2 border-2 border-black shadow-[2px_2px_0px_#000] transition-colors cursor-pointer ${focusRingClass} ${
              isLight
                ? 'bg-slate-100 text-slate-900 hover:bg-slate-200'
                : isUnderground
                ? 'bg-[#12182b] text-slate-100 hover:bg-[#1a2240]'
                : isCastle
                ? 'bg-[#1c0a0a] text-amber-100 hover:bg-[#2c1212]'
                : 'bg-slate-900 text-white hover:bg-slate-800'
            }`}
          >
            {isMobileMenuOpen ? (
              <X className="w-4 h-4" aria-hidden="true" />
            ) : (
              <Menu className="w-4 h-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {/* Smooth Collapsible Mobile Navigation Menu (Overlay — does not alter header height) */}
      <div
        id="mobile-nav-menu"
        aria-hidden={!isMobileMenuOpen}
        className={`lg:hidden absolute top-full left-0 right-0 z-50 grid transition-[grid-template-rows,opacity] duration-200 ease-out ${
          isMobileMenuOpen
            ? 'grid-rows-[1fr] opacity-100'
            : 'grid-rows-[0fr] opacity-0 pointer-events-none'
        }`}
      >
        <div className="overflow-hidden">
          <nav
            aria-label="Mobile navigation"
            className={`${mobileDrawerClass} px-3 py-3 space-y-2 max-h-[65dvh] overflow-y-auto max-[320px]:pr-4`}
          >
            {NAV_ITEMS.map(({ id, label, description, icon: Icon, activeClass }) => {
              const isActive = activeTab === id;
              return (
                <button
                  key={id}
                  type="button"
                  tabIndex={isMobileMenuOpen ? 0 : -1}
                  onClick={() => {
                    handleTabClick(id);
                    menuButtonRef.current?.focus();
                  }}
                  aria-current={isActive ? 'page' : undefined}
                  className={`mario-btn w-full px-3 py-2.5 text-left font-arcade flex items-center gap-2.5 cursor-pointer ${focusRingClass} ${
                    isActive ? activeClass : mobileInactiveItemClass
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span className="flex flex-col min-w-0">
                    <span className="text-[11px] leading-tight">{label}</span>
                    <span
                      className={`text-xs font-pixel leading-tight mt-0.5 ${
                        isActive
                          ? id === 'progress'
                            ? 'text-black/85'
                            : 'text-white/90'
                          : isLight
                          ? 'text-slate-600'
                          : 'text-slate-300'
                      }`}
                    >
                      {description}
                    </span>
                  </span>
                </button>
              );
            })}

            {/* Mobile Quick Controls (shown only on very small screens where header hides them) */}
            <div className="sm:hidden pt-2 mt-2 border-t-2 border-current/20 flex items-center gap-2 max-[319px]:flex-col max-[319px]:items-stretch">
              <button
                type="button"
                tabIndex={isMobileMenuOpen ? 0 : -1}
                onClick={handleToggleSound}
                className={`mario-btn flex-1 py-2 px-3 text-[9px] font-arcade flex items-center justify-center gap-1.5 cursor-pointer ${focusRingClass} ${
                  isMuted
                    ? isLight
                      ? 'bg-slate-200 text-slate-700'
                      : isUnderground
                      ? 'bg-[#12182b] text-slate-400'
                      : isCastle
                      ? 'bg-[#1c0a0a] text-amber-400/70'
                      : 'bg-slate-800 text-slate-300'
                    : 'bg-[#00a800] text-white'
                }`}
                aria-label="Toggle Sound"
                aria-pressed={!isMuted}
              >
                {isMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
                <span>{isMuted ? 'SFX OFF' : 'SFX ON'}</span>
              </button>

              <button
                type="button"
                tabIndex={isMobileMenuOpen ? 0 : -1}
                onClick={() => {
                  marioSound.playJump();
                  toggleTheme();
                }}
                className={`mario-btn flex-1 py-2 px-3 text-[9px] font-arcade flex items-center justify-center gap-1.5 cursor-pointer ${focusRingClass} ${
                  isUnderground
                    ? 'bg-[#2038ec] text-white'
                    : isCastle
                    ? 'bg-[#d82800] text-white'
                    : isLight
                    ? 'bg-[#0050d0] text-white'
                    : 'bg-[#b84418] text-white'
                }`}
                aria-label="Switch Theme"
              >
                <Palette className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span className="min-w-0 text-center">{getThemeLabel()}</span>
              </button>
            </div>
          </nav>
        </div>
      </div>
    </header>
  );
};
