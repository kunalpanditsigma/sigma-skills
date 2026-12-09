// Portal configuration: the only file you normally edit server-side.
//
// PERSONAS are the people a demo viewer can "sign in" as. Each one becomes the
// JWT that Sigma trusts, so keep identity, access and row-level security here,
// on the server, never in the browser.
//
// VIEWS map the portal's sidebar items to workbook pages (nodeId) or to a
// report. `minAccount: 'Pro'` hides a view from lighter account types.
//
// Replace every value marked EDIT. Use fictional people and emails on a domain
// you control (example.com is fine): Sigma provisions an embed user for each
// `sub` the first time it sees it.

module.exports = {
  // EDIT: shown in the portal header, the persona switcher and the inspector.
  company: 'Example Co',
  appName: 'Analytics Hub',

  // EDIT: the user attribute that drives row-level security in the workbook's
  // SQL sources (see reference/access-and-personas.md). Set to null if the
  // workbook has no attribute-based RLS.
  rlsAttribute: 'portal_scope',

  PERSONAS: {
    internal: {
      sub: 'ops.lead@example.com', first_name: 'Jordan', last_name: 'Reyes',
      label: 'Example Co · Internal', role: 'Operations lead · all accounts', avatar: 'JR',
      account_type: 'Pro',                                  // explore + edit + write-back
      user_attributes: { portal_scope: 'ALL' },
      controls: {},                                         // control-id -> value appended to the URL
    },
    manager: {
      sub: 'region.manager@example.com', first_name: 'Sam', last_name: 'Okafor',
      label: 'West Region', role: 'Regional manager', avatar: 'SO',
      account_type: 'Pro',
      user_attributes: { portal_scope: 'West' },
      controls: {},
    },
    client: {
      sub: 'client.viewer@example.com', first_name: 'Avery', last_name: 'Chen',
      label: 'Client view', role: 'External stakeholder · one account', avatar: 'AC',
      account_type: 'Essential',                            // drill, underlying data, download; no Edit
      user_attributes: { portal_scope: 'Account 042' },
      controls: {},
    },
  },
  defaultPersona: 'internal',

  // EDIT: page ids come from the workbook spec (pages[].id) or from the URL
  // (`:nodeId=` when you open a page in Sigma). `report: true` embeds REPORT_URL.
  VIEWS: {
    overview: { label: 'Overview', page: 'REPLACE_PAGE_ID', icon: 'chart' },
    detail:   { label: 'Detail', page: 'REPLACE_PAGE_ID', icon: 'table' },
    sandbox:  { label: 'Sandbox', page: 'REPLACE_PAGE_ID', icon: 'grid', minAccount: 'Pro' },
    report:   { label: 'Monthly Report', report: true, icon: 'doc', minAccount: 'Pro' },
  },
  defaultView: 'overview',

  // `none`: the portal sidebar is the only navigation (no Sigma toolbar).
  // `top`: shows Sigma's toolbar with Edit / Explore for creator account types.
  //        Those tools only appear on a WORKBOOK-level URL, never /page/<id>.
  menuPosition: 'none',
};
