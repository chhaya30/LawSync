export default function LawSyncLogo({ size = 34, showText = true, subtitle = 'LEGAL INTELLIGENCE' }) {
  return (
    <span className="lawsync-brand" aria-label="LAWSYNC">
      <span className="lawsync-mark" style={{ width: size, height: size }}>
        <svg viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" width={size * 0.62} height={size * 0.62}>
          <path d="M18 4L30 11V25L18 32L6 25V11L18 4Z" stroke="url(#ls_grad)" strokeWidth="2.2" strokeLinejoin="round" />
          <path d="M12.5 14H23.5M18 14V24M14 24H22" stroke="#F4F1FF" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="12.5" cy="18.2" r="2.1" fill="#E3C382" />
          <circle cx="23.5" cy="18.2" r="2.1" fill="#6FE0CA" />
          <defs>
            <linearGradient id="ls_grad" x1="6" y1="4" x2="30" y2="32" gradientUnits="userSpaceOnUse">
              <stop stopColor="#B8ACFF" />
              <stop offset="0.55" stopColor="#7C6DF0" />
              <stop offset="1" stopColor="#E3C382" />
            </linearGradient>
          </defs>
        </svg>
      </span>
      {showText && (
        <span className="lawsync-wordmark">
          <strong>LAWSYNC</strong>
          {subtitle && <small>{subtitle}</small>}
        </span>
      )}
    </span>
  )
}
