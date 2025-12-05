def get_time_modal_selector(driver) -> str:
    script = """
    function findElementByStyles(targetStyles) {
        const elements = document.querySelectorAll('*');
        for (const element of elements) {
            const computedStyles = window.getComputedStyle(element);
            let allStylesMatch = true;
            for (const prop in targetStyles) {
                // Special handling for percentage values that might be computed to pixels
                if (prop === 'height' && targetStyles[prop] === '100%') {
                    // We'll just check if computed height is roughly viewport height
                    // This is a simplification; a more robust check might compare percentage
                    // against parent or viewport depending on box-sizing and position
                    const viewportHeight = window.innerHeight;
                    if (Math.abs(parseFloat(computedStyles[prop]) - viewportHeight) > 1) { // Allow for 1px difference
                        allStylesMatch = false;
                        break;
                    }
                } else if (prop === 'background' && targetStyles[prop].includes('rgba')) {
                    // background can be tricky with shorthand and computed values
                    // We'll check for background-color primarily
                    const targetColor = targetStyles[prop].match(/rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)/);
                    if (targetColor) {
                        const computedBackgroundColor = computedStyles.backgroundColor;
                        const computedColorMatch = computedBackgroundColor.match(/rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)/) || computedBackgroundColor.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
                        if (!computedColorMatch || (computedColorMatch.length === 4 && computedColorMatch[1] !== targetColor[1] || computedColorMatch[2] !== targetColor[2] || computedColorMatch[3] !== targetColor[3]) || (computedColorMatch.length === 5 && computedColorMatch[4] !== targetColor[4])) {
                            allStylesMatch = false;
                            break;
                        }
                    } else if (computedStyles[prop] !== targetStyles[prop]) {
                        allStylesMatch = false;
                        break;
                    }
                } else if (computedStyles[prop] !== targetStyles[prop]) {
                    allStylesMatch = false;
                    break;
                }
            }
            if (allStylesMatch) {
                // Construct a robust selector
                if (element.id) {
                    return `#${element.id}`;
                } else if (element.tagName) {
                    // This is a simple case; more robust selectors would involve attributes or nth-child
                    return element.tagName.toLowerCase();
                }
            }
        }
        return null;
    }

    const targetStyles = {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        position: 'fixed',
        top: '0px', // computed styles often return '0px' instead of '0'
        right: '0px',
        left: '0px',
        height: '100%', // Special handling for this
        padding: '24px', // computed styles often return '24px'
        background: 'rgba(0, 0, 0, 0.7)', // Special handling for this
        color: 'rgb(255, 255, 255)', // computed styles often return 'rgb()'
        zIndex: '1300'
    };

    const selector = findElementByStyles(targetStyles);
    console.log('Detected time-limited modal selector:', selector);
    return selector;
    """
    return driver.execute_script(script)