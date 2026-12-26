/* Local stand-ins for the two components the File viewer used to supply.
   Same props, same job: a page container and an outbound link. */
import React from 'react';

export function FileCard({ children }: { children?: React.ReactNode; dir?: string; lang?: string }) {
    return <div className="tr-shell" dir="rtl" lang="ar">{children}</div>;
}

export function TextLink({ href, children }: { href: string; children?: React.ReactNode }) {
    return <a className="tr-link" href={href} target="_blank" rel="noreferrer">{children}</a>;
}
