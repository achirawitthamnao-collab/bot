import type { QueryKey, UseMutationOptions, UseMutationResult, UseQueryOptions, UseQueryResult } from "@tanstack/react-query";
import type { ActivityItem, Contact, ContactUpdate, HealthStatus, Interaction, ListContactsParams, NewContact, NewInteraction, NewStage, RecentActivityParams, Stage, StageReorder, StageUpdate, Summary, TagCount, Workspace, WorkspaceInit, WorkspaceUpdate } from "./api.schemas";
import { customFetch } from "../custom-fetch";
import type { ErrorType, BodyType } from "../custom-fetch";
type AwaitedInput<T> = PromiseLike<T> | T;
type Awaited<O> = O extends AwaitedInput<infer T> ? T : never;
type SecondParameter<T extends (...args: never) => unknown> = Parameters<T>[1];
/**
 * @summary Health check
 */
export declare const getHealthCheckUrl: () => string;
export declare const healthCheck: (options?: RequestInit) => Promise<HealthStatus>;
export declare const getHealthCheckQueryKey: () => readonly ["/api/healthz"];
export declare const getHealthCheckQueryOptions: <TData = Awaited<ReturnType<typeof healthCheck>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof healthCheck>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof healthCheck>>, TError, TData> & {
    queryKey: QueryKey;
};
export type HealthCheckQueryResult = NonNullable<Awaited<ReturnType<typeof healthCheck>>>;
export type HealthCheckQueryError = ErrorType<unknown>;
/**
 * @summary Health check
 */
export declare function useHealthCheck<TData = Awaited<ReturnType<typeof healthCheck>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof healthCheck>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
/**
 * @summary Get the single workspace configuration (relationship type + pipeline defaults)
 */
export declare const getGetWorkspaceUrl: () => string;
export declare const getWorkspace: (options?: RequestInit) => Promise<Workspace>;
export declare const getGetWorkspaceQueryKey: () => readonly ["/api/workspace"];
export declare const getGetWorkspaceQueryOptions: <TData = Awaited<ReturnType<typeof getWorkspace>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof getWorkspace>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof getWorkspace>>, TError, TData> & {
    queryKey: QueryKey;
};
export type GetWorkspaceQueryResult = NonNullable<Awaited<ReturnType<typeof getWorkspace>>>;
export type GetWorkspaceQueryError = ErrorType<unknown>;
/**
 * @summary Get the single workspace configuration (relationship type + pipeline defaults)
 */
export declare function useGetWorkspace<TData = Awaited<ReturnType<typeof getWorkspace>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof getWorkspace>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
/**
 * @summary Update workspace configuration
 */
export declare const getUpdateWorkspaceUrl: () => string;
export declare const updateWorkspace: (workspaceUpdate: WorkspaceUpdate, options?: RequestInit) => Promise<Workspace>;
export declare const getUpdateWorkspaceMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof updateWorkspace>>, TError, {
        data: BodyType<WorkspaceUpdate>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof updateWorkspace>>, TError, {
    data: BodyType<WorkspaceUpdate>;
}, TContext>;
export type UpdateWorkspaceMutationResult = NonNullable<Awaited<ReturnType<typeof updateWorkspace>>>;
export type UpdateWorkspaceMutationBody = BodyType<WorkspaceUpdate>;
export type UpdateWorkspaceMutationError = ErrorType<unknown>;
/**
 * @summary Update workspace configuration
 */
export declare const useUpdateWorkspace: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof updateWorkspace>>, TError, {
        data: BodyType<WorkspaceUpdate>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof updateWorkspace>>, TError, {
    data: BodyType<WorkspaceUpdate>;
}, TContext>;
/**
 * @summary Complete first-run setup (choose relationship type + stage names)
 */
export declare const getInitializeWorkspaceUrl: () => string;
export declare const initializeWorkspace: (workspaceInit: WorkspaceInit, options?: RequestInit) => Promise<Workspace>;
export declare const getInitializeWorkspaceMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof initializeWorkspace>>, TError, {
        data: BodyType<WorkspaceInit>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof initializeWorkspace>>, TError, {
    data: BodyType<WorkspaceInit>;
}, TContext>;
export type InitializeWorkspaceMutationResult = NonNullable<Awaited<ReturnType<typeof initializeWorkspace>>>;
export type InitializeWorkspaceMutationBody = BodyType<WorkspaceInit>;
export type InitializeWorkspaceMutationError = ErrorType<unknown>;
/**
 * @summary Complete first-run setup (choose relationship type + stage names)
 */
export declare const useInitializeWorkspace: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof initializeWorkspace>>, TError, {
        data: BodyType<WorkspaceInit>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof initializeWorkspace>>, TError, {
    data: BodyType<WorkspaceInit>;
}, TContext>;
/**
 * @summary List pipeline stages in order
 */
export declare const getListStagesUrl: () => string;
export declare const listStages: (options?: RequestInit) => Promise<Stage[]>;
export declare const getListStagesQueryKey: () => readonly ["/api/stages"];
export declare const getListStagesQueryOptions: <TData = Awaited<ReturnType<typeof listStages>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listStages>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof listStages>>, TError, TData> & {
    queryKey: QueryKey;
};
export type ListStagesQueryResult = NonNullable<Awaited<ReturnType<typeof listStages>>>;
export type ListStagesQueryError = ErrorType<unknown>;
/**
 * @summary List pipeline stages in order
 */
export declare function useListStages<TData = Awaited<ReturnType<typeof listStages>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listStages>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
export declare const getCreateStageUrl: () => string;
export declare const createStage: (newStage: NewStage, options?: RequestInit) => Promise<Stage>;
export declare const getCreateStageMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof createStage>>, TError, {
        data: BodyType<NewStage>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof createStage>>, TError, {
    data: BodyType<NewStage>;
}, TContext>;
export type CreateStageMutationResult = NonNullable<Awaited<ReturnType<typeof createStage>>>;
export type CreateStageMutationBody = BodyType<NewStage>;
export type CreateStageMutationError = ErrorType<unknown>;
export declare const useCreateStage: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof createStage>>, TError, {
        data: BodyType<NewStage>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof createStage>>, TError, {
    data: BodyType<NewStage>;
}, TContext>;
/**
 * @summary Set the full order of stages
 */
export declare const getReorderStagesUrl: () => string;
export declare const reorderStages: (stageReorder: StageReorder, options?: RequestInit) => Promise<Stage[]>;
export declare const getReorderStagesMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof reorderStages>>, TError, {
        data: BodyType<StageReorder>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof reorderStages>>, TError, {
    data: BodyType<StageReorder>;
}, TContext>;
export type ReorderStagesMutationResult = NonNullable<Awaited<ReturnType<typeof reorderStages>>>;
export type ReorderStagesMutationBody = BodyType<StageReorder>;
export type ReorderStagesMutationError = ErrorType<unknown>;
/**
 * @summary Set the full order of stages
 */
export declare const useReorderStages: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof reorderStages>>, TError, {
        data: BodyType<StageReorder>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof reorderStages>>, TError, {
    data: BodyType<StageReorder>;
}, TContext>;
export declare const getUpdateStageUrl: (id: string) => string;
export declare const updateStage: (id: string, stageUpdate: StageUpdate, options?: RequestInit) => Promise<Stage>;
export declare const getUpdateStageMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof updateStage>>, TError, {
        id: string;
        data: BodyType<StageUpdate>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof updateStage>>, TError, {
    id: string;
    data: BodyType<StageUpdate>;
}, TContext>;
export type UpdateStageMutationResult = NonNullable<Awaited<ReturnType<typeof updateStage>>>;
export type UpdateStageMutationBody = BodyType<StageUpdate>;
export type UpdateStageMutationError = ErrorType<unknown>;
export declare const useUpdateStage: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof updateStage>>, TError, {
        id: string;
        data: BodyType<StageUpdate>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof updateStage>>, TError, {
    id: string;
    data: BodyType<StageUpdate>;
}, TContext>;
export declare const getDeleteStageUrl: (id: string) => string;
export declare const deleteStage: (id: string, options?: RequestInit) => Promise<void>;
export declare const getDeleteStageMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof deleteStage>>, TError, {
        id: string;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof deleteStage>>, TError, {
    id: string;
}, TContext>;
export type DeleteStageMutationResult = NonNullable<Awaited<ReturnType<typeof deleteStage>>>;
export type DeleteStageMutationError = ErrorType<unknown>;
export declare const useDeleteStage: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof deleteStage>>, TError, {
        id: string;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof deleteStage>>, TError, {
    id: string;
}, TContext>;
export declare const getListContactsUrl: (params?: ListContactsParams) => string;
export declare const listContacts: (params?: ListContactsParams, options?: RequestInit) => Promise<Contact[]>;
export declare const getListContactsQueryKey: (params?: ListContactsParams) => readonly ["/api/contacts", ...ListContactsParams[]];
export declare const getListContactsQueryOptions: <TData = Awaited<ReturnType<typeof listContacts>>, TError = ErrorType<unknown>>(params?: ListContactsParams, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listContacts>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof listContacts>>, TError, TData> & {
    queryKey: QueryKey;
};
export type ListContactsQueryResult = NonNullable<Awaited<ReturnType<typeof listContacts>>>;
export type ListContactsQueryError = ErrorType<unknown>;
export declare function useListContacts<TData = Awaited<ReturnType<typeof listContacts>>, TError = ErrorType<unknown>>(params?: ListContactsParams, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listContacts>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
export declare const getCreateContactUrl: () => string;
export declare const createContact: (newContact: NewContact, options?: RequestInit) => Promise<Contact>;
export declare const getCreateContactMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof createContact>>, TError, {
        data: BodyType<NewContact>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof createContact>>, TError, {
    data: BodyType<NewContact>;
}, TContext>;
export type CreateContactMutationResult = NonNullable<Awaited<ReturnType<typeof createContact>>>;
export type CreateContactMutationBody = BodyType<NewContact>;
export type CreateContactMutationError = ErrorType<unknown>;
export declare const useCreateContact: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof createContact>>, TError, {
        data: BodyType<NewContact>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof createContact>>, TError, {
    data: BodyType<NewContact>;
}, TContext>;
export declare const getGetContactUrl: (id: string) => string;
export declare const getContact: (id: string, options?: RequestInit) => Promise<Contact>;
export declare const getGetContactQueryKey: (id: string) => readonly [`/api/contacts/${string}`];
export declare const getGetContactQueryOptions: <TData = Awaited<ReturnType<typeof getContact>>, TError = ErrorType<unknown>>(id: string, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof getContact>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof getContact>>, TError, TData> & {
    queryKey: QueryKey;
};
export type GetContactQueryResult = NonNullable<Awaited<ReturnType<typeof getContact>>>;
export type GetContactQueryError = ErrorType<unknown>;
export declare function useGetContact<TData = Awaited<ReturnType<typeof getContact>>, TError = ErrorType<unknown>>(id: string, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof getContact>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
export declare const getUpdateContactUrl: (id: string) => string;
export declare const updateContact: (id: string, contactUpdate: ContactUpdate, options?: RequestInit) => Promise<Contact>;
export declare const getUpdateContactMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof updateContact>>, TError, {
        id: string;
        data: BodyType<ContactUpdate>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof updateContact>>, TError, {
    id: string;
    data: BodyType<ContactUpdate>;
}, TContext>;
export type UpdateContactMutationResult = NonNullable<Awaited<ReturnType<typeof updateContact>>>;
export type UpdateContactMutationBody = BodyType<ContactUpdate>;
export type UpdateContactMutationError = ErrorType<unknown>;
export declare const useUpdateContact: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof updateContact>>, TError, {
        id: string;
        data: BodyType<ContactUpdate>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof updateContact>>, TError, {
    id: string;
    data: BodyType<ContactUpdate>;
}, TContext>;
export declare const getDeleteContactUrl: (id: string) => string;
export declare const deleteContact: (id: string, options?: RequestInit) => Promise<void>;
export declare const getDeleteContactMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof deleteContact>>, TError, {
        id: string;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof deleteContact>>, TError, {
    id: string;
}, TContext>;
export type DeleteContactMutationResult = NonNullable<Awaited<ReturnType<typeof deleteContact>>>;
export type DeleteContactMutationError = ErrorType<unknown>;
export declare const useDeleteContact: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof deleteContact>>, TError, {
        id: string;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof deleteContact>>, TError, {
    id: string;
}, TContext>;
export declare const getListInteractionsUrl: (id: string) => string;
export declare const listInteractions: (id: string, options?: RequestInit) => Promise<Interaction[]>;
export declare const getListInteractionsQueryKey: (id: string) => readonly [`/api/contacts/${string}/interactions`];
export declare const getListInteractionsQueryOptions: <TData = Awaited<ReturnType<typeof listInteractions>>, TError = ErrorType<unknown>>(id: string, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listInteractions>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof listInteractions>>, TError, TData> & {
    queryKey: QueryKey;
};
export type ListInteractionsQueryResult = NonNullable<Awaited<ReturnType<typeof listInteractions>>>;
export type ListInteractionsQueryError = ErrorType<unknown>;
export declare function useListInteractions<TData = Awaited<ReturnType<typeof listInteractions>>, TError = ErrorType<unknown>>(id: string, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listInteractions>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
export declare const getCreateInteractionUrl: (id: string) => string;
export declare const createInteraction: (id: string, newInteraction: NewInteraction, options?: RequestInit) => Promise<Interaction>;
export declare const getCreateInteractionMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof createInteraction>>, TError, {
        id: string;
        data: BodyType<NewInteraction>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof createInteraction>>, TError, {
    id: string;
    data: BodyType<NewInteraction>;
}, TContext>;
export type CreateInteractionMutationResult = NonNullable<Awaited<ReturnType<typeof createInteraction>>>;
export type CreateInteractionMutationBody = BodyType<NewInteraction>;
export type CreateInteractionMutationError = ErrorType<unknown>;
export declare const useCreateInteraction: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof createInteraction>>, TError, {
        id: string;
        data: BodyType<NewInteraction>;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof createInteraction>>, TError, {
    id: string;
    data: BodyType<NewInteraction>;
}, TContext>;
export declare const getDeleteInteractionUrl: (id: string) => string;
export declare const deleteInteraction: (id: string, options?: RequestInit) => Promise<void>;
export declare const getDeleteInteractionMutationOptions: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof deleteInteraction>>, TError, {
        id: string;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationOptions<Awaited<ReturnType<typeof deleteInteraction>>, TError, {
    id: string;
}, TContext>;
export type DeleteInteractionMutationResult = NonNullable<Awaited<ReturnType<typeof deleteInteraction>>>;
export type DeleteInteractionMutationError = ErrorType<unknown>;
export declare const useDeleteInteraction: <TError = ErrorType<unknown>, TContext = unknown>(options?: {
    mutation?: UseMutationOptions<Awaited<ReturnType<typeof deleteInteraction>>, TError, {
        id: string;
    }, TContext>;
    request?: SecondParameter<typeof customFetch>;
}) => UseMutationResult<Awaited<ReturnType<typeof deleteInteraction>>, TError, {
    id: string;
}, TContext>;
/**
 * @summary All unique tags with usage counts
 */
export declare const getListTagsUrl: () => string;
export declare const listTags: (options?: RequestInit) => Promise<TagCount[]>;
export declare const getListTagsQueryKey: () => readonly ["/api/tags"];
export declare const getListTagsQueryOptions: <TData = Awaited<ReturnType<typeof listTags>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listTags>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof listTags>>, TError, TData> & {
    queryKey: QueryKey;
};
export type ListTagsQueryResult = NonNullable<Awaited<ReturnType<typeof listTags>>>;
export type ListTagsQueryError = ErrorType<unknown>;
/**
 * @summary All unique tags with usage counts
 */
export declare function useListTags<TData = Awaited<ReturnType<typeof listTags>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof listTags>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
/**
 * @summary Top-level counts and recent activity
 */
export declare const getGetSummaryUrl: () => string;
export declare const getSummary: (options?: RequestInit) => Promise<Summary>;
export declare const getGetSummaryQueryKey: () => readonly ["/api/stats/summary"];
export declare const getGetSummaryQueryOptions: <TData = Awaited<ReturnType<typeof getSummary>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof getSummary>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof getSummary>>, TError, TData> & {
    queryKey: QueryKey;
};
export type GetSummaryQueryResult = NonNullable<Awaited<ReturnType<typeof getSummary>>>;
export type GetSummaryQueryError = ErrorType<unknown>;
/**
 * @summary Top-level counts and recent activity
 */
export declare function useGetSummary<TData = Awaited<ReturnType<typeof getSummary>>, TError = ErrorType<unknown>>(options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof getSummary>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
/**
 * @summary Latest interactions across all contacts
 */
export declare const getRecentActivityUrl: (params?: RecentActivityParams) => string;
export declare const recentActivity: (params?: RecentActivityParams, options?: RequestInit) => Promise<ActivityItem[]>;
export declare const getRecentActivityQueryKey: (params?: RecentActivityParams) => readonly ["/api/activity/recent", ...RecentActivityParams[]];
export declare const getRecentActivityQueryOptions: <TData = Awaited<ReturnType<typeof recentActivity>>, TError = ErrorType<unknown>>(params?: RecentActivityParams, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof recentActivity>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}) => UseQueryOptions<Awaited<ReturnType<typeof recentActivity>>, TError, TData> & {
    queryKey: QueryKey;
};
export type RecentActivityQueryResult = NonNullable<Awaited<ReturnType<typeof recentActivity>>>;
export type RecentActivityQueryError = ErrorType<unknown>;
/**
 * @summary Latest interactions across all contacts
 */
export declare function useRecentActivity<TData = Awaited<ReturnType<typeof recentActivity>>, TError = ErrorType<unknown>>(params?: RecentActivityParams, options?: {
    query?: UseQueryOptions<Awaited<ReturnType<typeof recentActivity>>, TError, TData>;
    request?: SecondParameter<typeof customFetch>;
}): UseQueryResult<TData, TError> & {
    queryKey: QueryKey;
};
export {};
//# sourceMappingURL=api.d.ts.map