tailwind.config = {
    darkMode: 'class',
    theme: {
        extend: {
            colors: {
                primary: 'var(--bg-primary)', // Dynamic
                secondary: 'var(--bg-secondary)', // Dynamic
                elevated: 'var(--card-bg)', // Dynamic
                accent: {
                    neon: '#0071E3',
                    purple: '#6366F1',
                    cyan: '#00B4FF',
                    green: '#34C759'
                },
                muted: 'var(--text-muted)', // Dynamic
                'muted-text': 'var(--text-dim)', // Dynamic
                // Map manager colors for unified fallback support
                mainbg: 'var(--bg-primary)',
                mainpanel: 'var(--bg-secondary)',
                mainborder: 'var(--card-border)',
                mainaccent: '#0071E3',
                mainpurple: '#6366F1',
                mainemerald: '#34C759',
                maintext: 'var(--text-main)',
                mainmuted: 'var(--text-muted)',
                maindim: 'var(--text-dim)'
            },
            borderRadius: {
                'xl': '1rem',
                '2xl': '1.25rem',
                '3xl': '1.5rem',
            }
        }
    }
}
