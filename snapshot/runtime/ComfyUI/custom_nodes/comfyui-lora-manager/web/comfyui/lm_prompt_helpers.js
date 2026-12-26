// Self-contained prompt & widget helpers for standalone ComfyUI-LoRA-Manager.

export function formatEmbeddingReference(relativePath) {
    const path = String(relativePath || '').replace(/\\/g, '/');
    if (!path || /\s/.test(path)) {
        throw new Error('Embedding path is empty or contains whitespace.');
    }
    if (path.startsWith('/') || /^[a-z]:/i.test(path) || path.split('/').some(part => part === '..')) {
        throw new Error('Embedding path must be relative to the models directory.');
    }
    return ('embedding:' + path.replace(/\.[^/.]+$/, '')).replace(/[()]/g, '\\$&');
}

export function commitWidget(app, node, widget, value) {
    const graph = node.graph || app.graph;
    if (widget.value === value) return;
    graph?.beforeChange?.();
    try {
        widget.value = value;
        const input = widget.inputEl || widget.element || widget.input;
        if (typeof input?.value === 'string' && typeof value === 'string') {
            input.value = value;
        }
        widget.callback?.call(widget, value, app.canvas, node);
    } finally {
        graph?.afterChange?.();
        graph?.setDirtyCanvas?.(true, true);
    }
}

export function replaceInputRange(input, text, start, end, finalCaret = start + text.length) {
    if (!input?.isConnected || !Number.isInteger(start) || !Number.isInteger(end) || start < 0 || end < start || end > input.value.length) {
        return false;
    }
    input.focus();
    input.setSelectionRange(start, end);
    let inserted = false;
    try {
        inserted = input.ownerDocument.execCommand('insertText', false, text);
    } catch {}
    if (!inserted) {
        input.setRangeText(text, start, end, 'end');
        input.dispatchEvent(new Event('input', { bubbles: true }));
    }
    const caret = Math.max(0, Math.min(input.value.length, finalCaret));
    input.setSelectionRange(caret, caret);
    return true;
}
