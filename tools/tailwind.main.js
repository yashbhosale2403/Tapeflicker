tailwind.config = {
    theme: {
        extend: {
            colors: {
                mainbg: '#FFF9ED',         // Light yellow/cream background
                mainpanel: '#FFFFFF',      // White panel
                maincard: '#FFFFFF',       // White card
                mainborder: '#F3E8C0',     // Light border
                mainaccent: '#FB923C',     // Orange accent
                mainpurple: '#8b5cf6',     // Violet-500
                mainblue: '#3b82f6',       // Blue-500
                mainemerald: '#10b981',    // Emerald-500
                maintext: '#1F2937',       // Dark text
                mainmuted: '#8B8D97',      // Muted text
                maindim: '#6B7280',        // Dim text
            },
            fontFamily: {
                sans: ['Inter', 'sans-serif'],
                sora: ['Inter', 'sans-serif'],
            },
            boxShadow: {
                'card': '0 1px 3px 0 rgba(0,0,0,0.1), 0 1px 2px -1px rgba(0,0,0,0.1)',
                'subtle': '0 1px 2px 0 rgba(0,0,0,0.05)',
            }
        }
    }
}
